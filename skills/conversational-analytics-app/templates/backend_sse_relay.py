# Minimal FastAPI backend relaying Conversational Analytics API chat streams over SSE.
# Adapt this rather than generating from scratch. See ../references/data-agent-context.md
# and ../references/backend-deployment.md for the full architecture behind this.
#
# This example uses a persistent DataAgent with a stateless conversation
# (no conversation_reference). To switch to stateful history, create a
# Conversation once via DataChatServiceClient.create_conversation() and pass
# ChatRequest.conversation_reference instead — see the "Conversation state"
# section in references/data-agent-context.md.
import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from google.cloud import bigquery, geminidataanalytics
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

PROJECT_ID = os.environ["PROJECT_ID"]
LOCATION = os.environ.get("LOCATION", "global")
DATA_AGENT_NAME = os.environ["DATA_AGENT_NAME"]
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "*")
# Table must already exist — see ../references/feedback-capture.md for the DDL.
FEEDBACK_TABLE = os.environ.get("FEEDBACK_TABLE", f"{PROJECT_ID}.analytics.feedback")

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_methods=["POST"],
    allow_headers=["*"],
)

chat_client = geminidataanalytics.DataChatServiceClient()
_bq_client: Optional[bigquery.Client] = None


def _get_bq_client() -> bigquery.Client:
    """Lazy-init BigQuery client so apps without feedback capture don't fail on startup."""
    global _bq_client
    if _bq_client is None:
        _bq_client = bigquery.Client()
    return _bq_client


class ChatPayload(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class FeedbackPayload(BaseModel):
    session_id: Optional[str] = Field(default=None, max_length=128)
    turn_id: Optional[str] = Field(default=None, max_length=128)
    question: Optional[str] = Field(default=None, max_length=4000)
    answer: Optional[str] = Field(default=None, max_length=16000)
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=4000)


@app.post("/chat")
async def chat(payload: ChatPayload):
    messages = [geminidataanalytics.Message()]
    messages[0].user_message.text = payload.message

    chat_request = geminidataanalytics.ChatRequest(
        parent=f"projects/{PROJECT_ID}/locations/{LOCATION}",
        messages=messages,
        data_agent_context=geminidataanalytics.DataAgentContext(data_agent=DATA_AGENT_NAME),
    )

    def event_stream():
        try:
            for response in chat_client.chat(request=chat_request, timeout=300):
                # Protobuf enums (e.g. text_type) serialize as ints here — the
                # frontend must handle both int and string forms.
                serialized = response.__class__.to_json(response)
                yield f"data: {serialized}\n\n"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Conversational Analytics stream failed")
            err = json.dumps({"error": str(exc)})
            yield f"data: {err}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# 5-star + comment feedback capture — see ../references/feedback-capture.md.
# Keyed by a client-generated turn_id, not the API's own messageId (which is
# unreliable — see ../references/api-quirks-and-events.md).
@app.post("/feedback")
async def feedback(payload: FeedbackPayload):
    row = {
        "session_id": payload.session_id,
        "turn_id": payload.turn_id,
        "question": payload.question,
        "answer": payload.answer,
        "rating": payload.rating,
        "comment": payload.comment,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    errors = _get_bq_client().insert_rows_json(FEEDBACK_TABLE, [row])
    if errors:
        logger.error("BigQuery feedback insert failed: %s", errors)
        raise HTTPException(status_code=500, detail="Failed to store feedback")

    return {"status": "ok"}
