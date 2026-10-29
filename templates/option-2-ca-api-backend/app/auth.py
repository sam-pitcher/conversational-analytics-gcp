"""Authentication, Endpoint Routing & RLS Pass-Through for CA API.

Key architectural rules enforced here:
1. Hostname Rule: Regardless of whether `gcp_location` is `global`, `us`, `eu`, or
   a specific region (`us-central1`, `europe-west2`), the API endpoint is ALWAYS
   `geminidataanalytics.googleapis.com` (never prefix with region).
2. BigQuery RLS Pass-Through: When a user Google OAuth access token is supplied in
   the `Authorization: Bearer <token>` header, the client is initialized with that
   user's credentials so BigQuery Row-Level Security (RLS) and Column Policy Tags
   evaluate against the end user's identity.
3. Looker Dual Authentication: Builds `geminidataanalytics.Credentials` for either
   Looker OAuth access tokens (`oauth.secret`) or Looker API keys (`oauth.token`).
"""

from __future__ import annotations

from typing import Optional
from google.api_core.client_options import ClientOptions
from google.oauth2.credentials import Credentials as GoogleOAuthCredentials
from google.cloud import geminidataanalytics

from app.config import Settings, settings

CA_API_ENDPOINT = "geminidataanalytics.googleapis.com"


def get_client_options() -> ClientOptions:
    """Return ClientOptions pinned to the canonical global CA API endpoint."""
    return ClientOptions(api_endpoint=CA_API_ENDPOINT)


def build_google_credentials(
    user_google_access_token: Optional[str] = None,
) -> Optional[GoogleOAuthCredentials]:
    """Build end-user Google OAuth credentials if a bearer token is provided.

    If `user_google_access_token` is None, returns None so the SDK falls back to
    Application Default Credentials (ADC).
    """
    if not user_google_access_token:
        return None
    token = user_google_access_token.removeprefix("Bearer ").strip()
    return GoogleOAuthCredentials(token=token)


def get_data_agent_client(
    user_google_access_token: Optional[str] = None,
) -> geminidataanalytics.DataAgentServiceClient:
    """Create a synchronous DataAgentServiceClient."""
    return geminidataanalytics.DataAgentServiceClient(
        credentials=build_google_credentials(user_google_access_token),
        client_options=get_client_options(),
    )


def get_data_chat_client(
    user_google_access_token: Optional[str] = None,
) -> geminidataanalytics.DataChatServiceClient:
    """Create a synchronous DataChatServiceClient."""
    return geminidataanalytics.DataChatServiceClient(
        credentials=build_google_credentials(user_google_access_token),
        client_options=get_client_options(),
    )


def get_async_data_chat_client(
    user_google_access_token: Optional[str] = None,
) -> geminidataanalytics.DataChatServiceAsyncClient:
    """Create an asynchronous DataChatServiceAsyncClient for non-blocking SSE streams."""
    return geminidataanalytics.DataChatServiceAsyncClient(
        credentials=build_google_credentials(user_google_access_token),
        client_options=get_client_options(),
    )


def build_looker_credentials(
    cfg: Settings = settings,
    looker_user_access_token: Optional[str] = None,
    force_looker: bool = False,
) -> Optional[geminidataanalytics.Credentials]:
    """Construct Looker `geminidataanalytics.Credentials` for `ChatRequest`.

    Supports:
    - Per-user Looker OAuth 2.0 access token (`Credentials.oauth.token.access_token`)
    - Service-level or user-mapped Looker API 3.0 keys (`Credentials.oauth.secret.client_id` / `client_secret`)
    """
    if not force_looker and cfg.ca_datasource_type != "looker":
        return None

    if cfg.looker_auth_type == "oauth" or looker_user_access_token:
        if not looker_user_access_token:
            raise ValueError(
                "Looker OAuth mode requires `looker_user_access_token` in request."
            )
        return geminidataanalytics.Credentials(
            oauth=geminidataanalytics.OAuthCredentials(
                token=geminidataanalytics.OAuthCredentials.TokenBased(
                    access_token=looker_user_access_token
                )
            )
        )

    if not cfg.looker_client_id or not cfg.looker_client_secret:
        raise ValueError(
            "Looker API key mode requires LOOKER_CLIENT_ID and LOOKER_CLIENT_SECRET."
        )
    return geminidataanalytics.Credentials(
        oauth=geminidataanalytics.OAuthCredentials(
            secret=geminidataanalytics.OAuthCredentials.SecretBased(
                client_id=cfg.looker_client_id,
                client_secret=cfg.looker_client_secret,
            )
        )
    )
