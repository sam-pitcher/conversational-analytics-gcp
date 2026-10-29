"""Direct Cloud Databases (`v1beta:queryData`) Helper for AlloyDB, Spanner, and Cloud SQL.

Implements the synchronous `queryData` REST endpoint documented in
`data-agent-authored-context-databases` for generating and executing parameterized
SQL against AlloyDB, Spanner, or Cloud SQL instances.
"""

from __future__ import annotations

from typing import Any, Optional
import google.auth
from google.auth.transport.requests import Request
import httpx

from app.config import Settings, settings


async def query_cloud_database(
    prompt: str,
    datasource_references: dict[str, Any],
    parameterized_secure_views_only: bool = True,
    user_google_access_token: Optional[str] = None,
    cfg: Settings = settings,
) -> dict[str, Any]:
    """Call `v1beta/projects/{project}/locations/{location}:queryData` for Cloud Databases."""
    if user_google_access_token:
        bearer_token = user_google_access_token.removeprefix("Bearer ").strip()
    else:
        creds, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        creds.refresh(Request())
        bearer_token = creds.token

    url = (
        f"https://geminidataanalytics.googleapis.com/v1beta/"
        f"{cfg.parent}:queryData"
    )
    payload = {
        "parent": cfg.parent,
        "prompt": prompt,
        "context": {
            "datasourceReferences": datasource_references,
        },
        "generationOptions": {
            "generateQueryResult": True,
            "generateNaturalLanguageAnswer": True,
            "generateExplanation": True,
            "parameterizedSecureViewsOnly": parameterized_secure_views_only,
        },
    }

    async with httpx.AsyncClient(timeout=cfg.ca_stream_timeout_seconds) as client:
        response = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {bearer_token}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        response.raise_for_status()
        return response.json()
