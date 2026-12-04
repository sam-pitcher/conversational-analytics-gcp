"""Streaming Response Parser & Vega-Lite Serializer for CA API (`DataChatService`).

Handles:
1. Classifying `TextMessage.TextType` (`THOUGHT`, `PROGRESS`, `FINAL_RESPONSE`).
2. Filtering out Looker helper queries (`_sample_values` suffix in `DataMessage.query.name`)
   so only primary analytical queries are surfaced as SQL/Explore citations.
3. Recursively converting `proto.marshal.collections.maps.MapComposite` and
   `RepeatedComposite` objects in `ChartResult.vega_config` and `DataResult.data`
   into standard JSON-serializable Python dicts/lists for `vegaEmbed`.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator, Optional
import proto
from google.cloud import geminidataanalytics

from app.auth import get_async_data_chat_client
from app.config import Settings, settings
from app.memory import ConversationMemoryManager, memory_manager


def proto_Composite_to_python(obj: Any) -> Any:
    """Recursively convert protobuf / proto-plus MapComposite & RepeatedComposite to plain Python."""
    if isinstance(obj, proto.marshal.collections.maps.MapComposite) or isinstance(
        obj, dict
    ):
        return {k: proto_Composite_to_python(v) for k, v in obj.items()}
    if isinstance(
        obj, proto.marshal.collections.repeated.RepeatedComposite
    ) or isinstance(obj, (list, tuple)):
        return [proto_Composite_to_python(v) for v in obj]
    return obj


def is_internal_sample_values_query(query_name: Optional[str]) -> bool:
    """Return True if the DataQuery is an internal Looker helper query (`_sample_values`)."""
    if not query_name:
        return False
    return query_name.strip().endswith("_sample_values")


def parse_system_message(
    sys_msg: geminidataanalytics.SystemMessage,
) -> list[dict[str, Any]]:
    """Parse a single `SystemMessage` into one or more structured SSE event dicts."""
    events: list[dict[str, Any]] = []

    # 1. TextMessage (THOUGHT, PROGRESS, FINAL_RESPONSE)
    if "text" in sys_msg:
        text_msg = sys_msg.text
        joined_text = "".join(text_msg.parts)
        text_type_enum = geminidataanalytics.TextMessage.TextType
        if text_msg.text_type == text_type_enum.THOUGHT:
            events.append({"event": "thought", "data": {"text": joined_text}})
        elif text_msg.text_type == text_type_enum.PROGRESS:
            events.append({"event": "progress", "data": {"text": joined_text}})
        else:
            events.append({"event": "final_response", "data": {"text": joined_text}})

    # 2. SchemaMessage (resolved data sources)
    if "schema" in sys_msg:
        schema_msg = sys_msg.schema
        if "result" in schema_msg:
            datasources = [
                ds.bigquery_table_reference.table_id
                or ds.looker_explore_reference.explore
                for ds in schema_msg.result.datasources
            ]
            events.append(
                {"event": "schema_resolved", "data": {"datasources": datasources}}
            )

    # 3. DataMessage (generated SQL / Looker query + result rows)
    if "data" in sys_msg:
        data_msg = sys_msg.data
        if "query" in data_msg:
            q = data_msg.query
            if not is_internal_sample_values_query(q.name):
                events.append(
                    {
                        "event": "data_query",
                        "data": {
                            "name": q.name,
                            "question": q.question,
                        },
                    }
                )
        if "generated_sql" in data_msg and data_msg.generated_sql:
            events.append(
                {
                    "event": "generated_sql",
                    "data": {"sql": data_msg.generated_sql},
                }
            )
        if "result" in data_msg:
            rows = proto_Composite_to_python(data_msg.result.data)
            events.append(
                {
                    "event": "data_result",
                    "data": {
                        "name": data_msg.result.name,
                        "row_count": len(rows),
                        "rows": rows,
                    },
                }
            )

    # 4. ChartMessage (Vega-Lite specification)
    if "chart" in sys_msg:
        chart_msg = sys_msg.chart
        if "result" in chart_msg:
            vega_spec = proto_Composite_to_python(chart_msg.result.vega_config)
            events.append(
                {
                    "event": "chart_result",
                    "data": {
                        "vega_lite_spec": vega_spec,
                    },
                }
            )

    # 5. ErrorMessage
    if "error" in sys_msg:
        events.append(
            {
                "event": "error",
                "data": {"message": sys_msg.error.text},
            }
        )

    return events


async def stream_chat_sse(
    chat_request: geminidataanalytics.ChatRequest,
    conversation_id: str,
    question: str,
    is_stateless: bool,
    user_google_access_token: Optional[str] = None,
    mem_mgr: ConversationMemoryManager = memory_manager,
    cfg: Settings = settings,
) -> AsyncIterator[str]:
    """Stream `ChatMessage` responses from CA API as Server-Sent Events (SSE)."""
    import threading
    import time

    start_ts = time.perf_counter()
    client = get_async_data_chat_client(user_google_access_token)
    final_text_chunks: list[str] = []
    generated_sql_queries: list[str] = []

    try:
        stream = await client.chat(
            request=chat_request,
            timeout=cfg.ca_stream_timeout_seconds,
        )
        async for chunk in stream:
            if "system_message" not in chunk:
                continue
            parsed_events = parse_system_message(chunk.system_message)
            for ev in parsed_events:
                if ev["event"] == "final_response":
                    final_text_chunks.append(ev["data"]["text"])
                elif ev["event"] == "generated_sql":
                    generated_sql_queries.append(ev["data"]["sql"])
                payload = json.dumps(ev["data"], default=str)
                yield f"event: {ev['event']}\ndata: {payload}\n\n"

        final_answer = "\n".join(final_text_chunks)
        if is_stateless and final_text_chunks:
            mem_mgr.append_stateless_turn(
                conversation_id=conversation_id,
                user_question=question,
                final_agent_text=final_answer,
            )

        total_duration_sec = round(time.perf_counter() - start_ts, 3)
        if cfg.enable_bq_logging:
            def _bg_log() -> None:
                try:
                    from app.bq_logger import bq_logger

                    bq_logger.log_interaction(
                        conversation_id=conversation_id,
                        agent_id=cfg.ca_data_agent_id,
                        interaction_type="chat_turn",
                        content=final_answer,
                        summary=generated_sql_queries[-1] if generated_sql_queries else None,
                        total_duration=total_duration_sec,
                        user_query=question,
                        raw_json={
                            "generated_sql": generated_sql_queries,
                            "datasource_type": cfg.ca_datasource_type,
                        },
                    )
                except Exception:
                    pass

            threading.Thread(target=_bg_log, daemon=True).start()

        yield "event: done\ndata: {}\n\n"
    except Exception as exc:
        err_payload = json.dumps({"message": str(exc)})
        yield f"event: error\ndata: {err_payload}\n\n"


async def stream_looker_native_chat_sse(
    conversation_id: str,
    question: str,
    agent_id: Optional[str] = None,
    thinking_mode: Optional[str] = None,
    persist_messages: Optional[bool] = None,
    looker_user_access_token: Optional[str] = None,
    cfg: Settings = settings,
) -> AsyncIterator[str]:
    """Stream a Looker query via Native Looker 4.0 `/api/4.0/conversational_analytics/chat` as SSE.

    Used when `CA_DATASOURCE_TYPE=looker` and `LOOKER_CA_ENGINE=looker_api`, or directly via
    `POST /v1/looker-native/chat/stream`.

    Implements official Looker API 4.0 best practices:
    1. True incremental HTTP streaming of `ChatMessage` JSON chunks into SSE events.
    2. Optional `thinking_mode` (`"FAST"` | `"THINKING"`; Looker defaults to `"FAST"`).
    3. Post-turn persistence of the user prompt and all non-error system messages via
       `POST /api/4.0/conversations/{conversation_id}/messages` so multi-turn memory is preserved.
    """
    from datetime import datetime, timezone
    import logging
    import threading
    import time
    from app.looker_native_ca import looker_native_client, parse_looker_chat_to_sse_events

    logger = logging.getLogger(__name__)
    start_ts = time.perf_counter()
    turn_timestamp = datetime.now(timezone.utc).isoformat()
    final_text_chunks: list[str] = []
    generated_sql_queries: list[str] = []
    collected_system_messages: list[dict[str, Any]] = []

    raw_thinking = (thinking_mode if thinking_mode is not None else cfg.ca_thinking_mode).upper()
    resolved_thinking = raw_thinking if raw_thinking in ("FAST", "THINKING") else None
    should_persist = (
        persist_messages if persist_messages is not None else cfg.looker_auto_persist_messages
    )

    try:
        looker_conv_id = await looker_native_client.ensure_conversation(
            conversation_id=conversation_id,
            agent_id=agent_id,
            looker_access_token=looker_user_access_token,
        )
        async for raw_chunk in looker_native_client.stream_conversational_analytics_chat(
            conversation_id=looker_conv_id,
            user_message=question,
            thinking_mode=resolved_thinking,  # type: ignore[arg-type]
            looker_access_token=looker_user_access_token,
        ):
            if isinstance(raw_chunk, dict) and "error" not in raw_chunk:
                collected_system_messages.append(raw_chunk)

            events = parse_looker_chat_to_sse_events(
                raw_chunk,
                looker_instance_uri=cfg.looker_instance_uri,
            )
            for ev in events:
                if ev["event"] == "final_response":
                    final_text_chunks.append(ev["data"]["text"])
                elif ev["event"] == "generated_sql":
                    generated_sql_queries.append(ev["data"]["sql"])
                payload = json.dumps(ev["data"], default=str)
                yield f"event: {ev['event']}\ndata: {payload}\n\n"

        persisted = False
        if should_persist and collected_system_messages:
            try:
                await looker_native_client.persist_turn_messages(
                    conversation_id=looker_conv_id,
                    user_message=question,
                    system_messages=collected_system_messages,
                    timestamp=turn_timestamp,
                    looker_access_token=looker_user_access_token,
                )
                persisted = True
            except Exception as persist_exc:
                logger.warning(
                    "Failed to persist Looker conversation %s messages: %s",
                    looker_conv_id,
                    persist_exc,
                )
                warn_payload = json.dumps(
                    {
                        "message": f"Turn answered but failed to persist history to Looker: {persist_exc}",
                        "conversation_id": looker_conv_id,
                    }
                )
                yield f"event: warning\ndata: {warn_payload}\n\n"

        final_answer = "\n".join(final_text_chunks)
        total_duration_sec = round(time.perf_counter() - start_ts, 3)

        if cfg.enable_bq_logging:
            def _bg_log() -> None:
                try:
                    from app.bq_logger import bq_logger

                    bq_logger.log_interaction(
                        conversation_id=looker_conv_id,
                        agent_id=agent_id or cfg.looker_agent_id or cfg.ca_data_agent_id,
                        interaction_type="looker_native_chat_turn",
                        content=final_answer,
                        summary=generated_sql_queries[-1] if generated_sql_queries else None,
                        total_duration=total_duration_sec,
                        user_query=question,
                        raw_json={
                            "datasource_type": "looker",
                            "looker_ca_engine": "looker_api",
                            "looker_conversation_id": looker_conv_id,
                            "thinking_mode": resolved_thinking or "FAST",
                            "messages_persisted": persisted,
                        },
                    )
                except Exception:
                    pass

            threading.Thread(target=_bg_log, daemon=True).start()

        done_payload = json.dumps(
            {
                "conversation_id": looker_conv_id,
                "persisted": persisted,
            }
        )
        yield f"event: done\ndata: {done_payload}\n\n"
    except Exception as exc:
        err_payload = json.dumps({"message": str(exc)})
        yield f"event: error\ndata: {err_payload}\n\n"


