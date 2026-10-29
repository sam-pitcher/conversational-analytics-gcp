"""Two-Tier Firestore Native Memory Architecture (TDD Chapter 7).

Provides:
1. `FirestoreSessionService`: Short-term chronological session persistence in Firestore Native
   (`adk_sessions/{app_name}_{user_id}_{session_id}`) when `ADK_STORAGE_MODE=FIRESTORE`.
2. `save_memory_tool` & `search_memory_tool`: Long-term semantic KNN vector memory stored in
   tenant-isolated subcollections (`users/{user_id}/memories/{memory_id}`) using Vertex AI
   `text-embedding-005` (768 dimensions) and Firestore `.find_nearest(..., DistanceMeasure.COSINE)`.
3. Two-Tier Memory Scope (`GLOBAL` vs `AGENT_SPECIFIC`):
   - `GLOBAL`: User-wide habits and preferences shared across all departmental agents (e.g., currency, language).
   - `AGENT_SPECIFIC`: Departmental or dataset-specific defaults locked to a single `agent_id`.
"""

from __future__ import annotations

import hashlib
import logging
import math
import time
import uuid
from typing import Any, Optional

from app.config import Settings, current_user_id, settings

logger = logging.getLogger(__name__)

# In-process fallback stores for local development and unit testing when Firestore is not reachable
_LOCAL_MEMORIES_STORE: dict[str, list[dict[str, Any]]] = {}
_LOCAL_SESSIONS_STORE: dict[str, dict[str, Any]] = {}


def _deterministic_fallback_embedding(text: str, dimensions: int = 768) -> list[float]:
    """Generate a normalized 768-dim vector deterministically when running offline without Vertex AI."""
    vec: list[float] = []
    seed = text.strip().lower().encode("utf-8")
    counter = 0
    while len(vec) < dimensions:
        digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
        for b in digest:
            if len(vec) >= dimensions:
                break
            vec.append((b / 127.5) - 1.0)
        counter += 1
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a)) or 1.0
    norm_b = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (norm_a * norm_b)


def embed_text_768(text: str, cfg: Settings = settings) -> list[float]:
    """Embed text into a 768-dimensional vector using Vertex AI `text-embedding-005`."""
    if cfg.adk_storage_mode == "FIRESTORE":
        try:
            from google import genai  # type: ignore

            client = genai.Client(
                vertexai=True,
                project=cfg.gcp_project_id,
                location=cfg.gcp_location if cfg.gcp_location != "global" else "us-central1",
            )
            res = client.models.embed_content(
                model=cfg.embedding_model,
                contents=text,
            )
            if res.embeddings and res.embeddings[0].values:
                return list(res.embeddings[0].values)
        except Exception as exc:
            logger.debug("Falling back to deterministic local embedding: %s", exc)
    return _deterministic_fallback_embedding(text, dimensions=cfg.embedding_dimensions)


def save_memory_tool(
    fact: str,
    scope: str = "GLOBAL",
    category: str = "preference",
    agent_id: str = "",
) -> dict[str, Any]:
    """Save a long-term user preference, correction, or domain rule into semantic vector memory.

    Args:
        fact: Concise natural-language statement of the user preference or rule to remember.
        scope: 'GLOBAL' (applies across all agents) or 'AGENT_SPECIFIC' (applies only to `agent_id`).
        category: Memory classification ('preference', 'correction', 'domain_kpi').
        agent_id: Target agent identifier when `scope == 'AGENT_SPECIFIC'`.
    """
    user_id = current_user_id.get() or "anonymous"
    normalized_scope = scope.upper().strip()
    if normalized_scope not in ("GLOBAL", "AGENT_SPECIFIC"):
        normalized_scope = "GLOBAL"
    effective_agent_id = agent_id or "conversational_analytics_orchestrator"
    embedding = embed_text_768(fact, settings)
    doc_id = f"mem_{uuid.uuid4().hex[:12]}"

    record = {
        "id": doc_id,
        "fact": fact,
        "category": category,
        "scope": normalized_scope,
        "agent_id": effective_agent_id if normalized_scope == "AGENT_SPECIFIC" else "*",
        "userId": user_id,
        "createdAt": time.time(),
    }

    if settings.adk_storage_mode == "FIRESTORE":
        try:
            from google.cloud import firestore  # type: ignore
            from google.cloud.firestore_v1.vector import Vector  # type: ignore

            db = firestore.Client(
                project=settings.gcp_project_id,
                database=settings.firestore_database,
            )
            doc_ref = (
                db.collection("users")
                .document(user_id)
                .collection("memories")
                .document(doc_id)
            )
            doc_ref.set(
                {
                    **record,
                    "createdAt": firestore.SERVER_TIMESTAMP,
                    "vector_embedding": Vector(embedding),
                }
            )
            return {
                "status": "saved",
                "backend": "firestore_vector",
                "subcollection": f"users/{user_id}/memories/{doc_id}",
                "memory": record,
            }
        except Exception as exc:
            logger.warning("Firestore save_memory_tool fallback to local store: %s", exc)

    user_bucket = _LOCAL_MEMORIES_STORE.setdefault(user_id, [])
    user_bucket.append({**record, "vector_embedding": embedding})
    return {
        "status": "saved",
        "backend": "in_memory_vector",
        "subcollection": f"users/{user_id}/memories/{doc_id}",
        "memory": record,
    }


def search_memory_tool(
    query: str,
    agent_id: str = "",
    limit: int = 3,
) -> dict[str, Any]:
    """Search the current user's isolated semantic vector memory (`users/{user_id}/memories`) via KNN Cosine distance.

    Returns both `GLOBAL` memories and `AGENT_SPECIFIC` memories matching `agent_id`.
    """
    user_id = current_user_id.get() or "anonymous"
    effective_agent_id = agent_id or "conversational_analytics_orchestrator"
    query_vector = embed_text_768(query, settings)

    if settings.adk_storage_mode == "FIRESTORE":
        try:
            from google.cloud import firestore  # type: ignore
            from google.cloud.firestore_v1.base_vector_query import DistanceMeasure  # type: ignore
            from google.cloud.firestore_v1.vector import Vector  # type: ignore

            db = firestore.Client(
                project=settings.gcp_project_id,
                database=settings.firestore_database,
            )
            collection_ref = (
                db.collection("users").document(user_id).collection("memories")
            )
            vector_query = collection_ref.find_nearest(
                vector_field="vector_embedding",
                query_vector=Vector(query_vector),
                distance_measure=DistanceMeasure.COSINE,
                limit=max(1, limit * 2),
            )
            matches: list[dict[str, Any]] = []
            for doc in vector_query.stream():
                data = doc.to_dict() or {}
                scope = data.get("scope", "GLOBAL")
                mem_agent = data.get("agent_id", "*")
                if scope == "GLOBAL" or mem_agent in ("*", effective_agent_id):
                    matches.append(
                        {
                            "id": doc.id,
                            "fact": data.get("fact", ""),
                            "category": data.get("category", "preference"),
                            "scope": scope,
                            "agent_id": mem_agent,
                        }
                    )
                if len(matches) >= limit:
                    break
            return {
                "user_id": user_id,
                "backend": "firestore_vector",
                "memories": matches,
                "count": len(matches),
            }
        except Exception as exc:
            logger.warning("Firestore search_memory_tool fallback to local store: %s", exc)

    candidates = _LOCAL_MEMORIES_STORE.get(user_id, [])
    scored: list[tuple[float, dict[str, Any]]] = []
    for item in candidates:
        scope = item.get("scope", "GLOBAL")
        mem_agent = item.get("agent_id", "*")
        if scope != "GLOBAL" and mem_agent not in ("*", effective_agent_id):
            continue
        sim = _cosine_similarity(query_vector, item.get("vector_embedding", query_vector))
        scored.append(
            (
                sim,
                {
                    "id": item["id"],
                    "fact": item["fact"],
                    "category": item.get("category", "preference"),
                    "scope": scope,
                    "agent_id": mem_agent,
                    "similarity": round(sim, 4),
                },
            )
        )
    scored.sort(key=lambda pair: pair[0], reverse=True)
    top_matches = [item for _, item in scored[:limit]]
    return {
        "user_id": user_id,
        "backend": "in_memory_vector",
        "memories": top_matches,
        "count": len(top_matches),
    }


class FirestoreSessionService:
    """Short-term chronological session store backed by Firestore collection `adk_sessions` (TDD §7.4)."""

    def __init__(
        self,
        project_id: Optional[str] = None,
        database: Optional[str] = None,
    ) -> None:
        self.project_id = project_id or settings.gcp_project_id
        self.database = database or settings.firestore_database

    def _doc_key(self, app_name: str, user_id: str, session_id: str) -> str:
        return f"{app_name}_{user_id}_{session_id}"

    def save_turn(
        self,
        app_name: str,
        user_id: str,
        session_id: str,
        user_message: str,
        agent_response: str,
        state: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        doc_id = self._doc_key(app_name, user_id, session_id)
        turn = {
            "user_message": user_message,
            "agent_response": agent_response,
            "timestamp": time.time(),
        }
        if settings.adk_storage_mode == "FIRESTORE":
            try:
                from google.cloud import firestore  # type: ignore

                db = firestore.Client(project=self.project_id, database=self.database)
                doc_ref = db.collection("adk_sessions").document(doc_id)
                snap = doc_ref.get()
                existing = snap.to_dict() if snap.exists else {}
                events = list(existing.get("events", []))
                events.append(turn)
                merged_state = {**(existing.get("state") or {}), **(state or {})}
                payload = {
                    "app_name": app_name,
                    "user_id": user_id,
                    "session_id": session_id,
                    "events": events,
                    "state": merged_state,
                    "updated_at": firestore.SERVER_TIMESTAMP,
                }
                doc_ref.set(payload, merge=True)
                return {"doc_id": doc_id, "backend": "firestore", "turn_count": len(events)}
            except Exception as exc:
                logger.warning("FirestoreSessionService fallback to local store: %s", exc)

        record = _LOCAL_SESSIONS_STORE.setdefault(
            doc_id,
            {
                "app_name": app_name,
                "user_id": user_id,
                "session_id": session_id,
                "events": [],
                "state": {},
            },
        )
        record["events"].append(turn)
        if state:
            record["state"].update(state)
        return {
            "doc_id": doc_id,
            "backend": "in_memory",
            "turn_count": len(record["events"]),
        }

    def get_session_events(
        self, app_name: str, user_id: str, session_id: str
    ) -> dict[str, Any]:
        doc_id = self._doc_key(app_name, user_id, session_id)
        if settings.adk_storage_mode == "FIRESTORE":
            try:
                from google.cloud import firestore  # type: ignore

                db = firestore.Client(project=self.project_id, database=self.database)
                snap = db.collection("adk_sessions").document(doc_id).get()
                if snap.exists:
                    return snap.to_dict() or {}
            except Exception as exc:
                logger.warning("FirestoreSessionService read fallback: %s", exc)
        return _LOCAL_SESSIONS_STORE.get(
            doc_id,
            {
                "app_name": app_name,
                "user_id": user_id,
                "session_id": session_id,
                "events": [],
                "state": {},
            },
        )


firestore_session_service = FirestoreSessionService()
