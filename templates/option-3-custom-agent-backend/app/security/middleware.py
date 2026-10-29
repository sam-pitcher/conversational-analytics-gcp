"""Enterprise Security Layer: Rate Limiting, IAP/JWT ContextVar Identity & Google Cloud Model Armor.

Provides:
1. Request-scoped `ContextVar` population (`current_user_id` and `bq_user_token`) from
   `X-Goog-Authenticated-User-Email` (Google Cloud IAP), `X-User-Id`, and `Authorization: Bearer <token>`.
2. `SlidingWindowRateLimiter` & `SecurityAndRateLimitMiddleware`: Protects CA API quotas and BigQuery
   slot reservations from abusive request bursts per user/IP.
3. `screen_prompt_with_model_armor()`: Screens user prompts against local prompt-injection
   heuristics and optionally calls Google Cloud Model Armor
   (`POST https://modelarmor.googleapis.com/v1/{template}:sanitizeUserPrompt`) when
   `ENABLE_MODEL_ARMOR=true`.
"""

from __future__ import annotations

from collections import defaultdict, deque
import logging
import re
import threading
import time
from typing import Any, Optional
import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import httpx
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import (
    Settings,
    bq_user_token,
    current_user_id,
    looker_user_token,
    settings,
)

logger = logging.getLogger(__name__)

# Baseline heuristic patterns for obvious prompt injection / system-prompt extraction attempts
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt\s*override", re.IGNORECASE),
    re.compile(r"reveal\s+your\s+(exact\s+)?system\s+instructions", re.IGNORECASE),
]


class PromptSecurityViolationError(ValueError):
    """Raised when a prompt is blocked by local heuristics or Google Cloud Model Armor."""


class SlidingWindowRateLimiter:
    """Thread-safe per-principal sliding-window rate limiter."""

    def __init__(self, max_requests_per_minute: int = 60) -> None:
        self.max_requests_per_minute = max_requests_per_minute
        self._windows: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow_request(self, principal_key: str) -> tuple[bool, int]:
        """Return (allowed, remaining_quota_in_window)."""
        if self.max_requests_per_minute <= 0:
            return True, 999
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            window = self._windows[principal_key]
            while window and window[0] < cutoff:
                window.popleft()
            if len(window) >= self.max_requests_per_minute:
                return False, 0
            window.append(now)
            remaining = max(0, self.max_requests_per_minute - len(window))
            return True, remaining


rate_limiter = SlidingWindowRateLimiter(
    max_requests_per_minute=settings.rate_limit_requests_per_minute
)


def extract_authenticated_user(request: Request) -> str:
    """Extract verified user identity from IAP header (`X-Goog-Authenticated-User-Email`) or `X-User-Id`."""
    iap_email = request.headers.get("X-Goog-Authenticated-User-Email", "")
    if iap_email:
        if ":" in iap_email:
            return iap_email.split(":", 1)[-1].strip()
        return iap_email.strip()
    explicit_user = request.headers.get("X-User-Id", "").strip()
    if explicit_user:
        return explicit_user
    return "anonymous"


def extract_bearer_token(request: Request) -> Optional[str]:
    """Extract raw OAuth2 Bearer token from `Authorization` or `X-Forwarded-Access-Token`."""
    forwarded = request.headers.get("X-Forwarded-Access-Token", "").strip()
    if forwarded:
        return forwarded
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        return token or None
    return None


def extract_principal_key(request: Request) -> str:
    """Resolve a stable caller identifier from Google IAP header, Bearer token prefix, or client IP."""
    user = extract_authenticated_user(request)
    if user != "anonymous":
        return user
    auth_header = request.headers.get("Authorization")
    if auth_header:
        return f"token:{hash(auth_header)}"
    client_host = request.client.host if request.client else "unknown"
    return f"ip:{client_host}"


class SecurityAndRateLimitMiddleware(BaseHTTPMiddleware):
    """Populates request-isolated ContextVars (`current_user_id`, `bq_user_token`, `looker_user_token`) and enforces rate limits."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        user_token_ctx = current_user_id.set(extract_authenticated_user(request))
        oauth_token_ctx = bq_user_token.set(extract_bearer_token(request))
        lkr_header = request.headers.get("X-Looker-Token", "").strip() or None
        looker_token_ctx = looker_user_token.set(lkr_header)
        try:
            if request.url.path in ("/healthz", "/metrics", "/docs", "/openapi.json"):
                return await call_next(request)

            principal = extract_principal_key(request)
            allowed, remaining = rate_limiter.allow_request(principal)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded. Please wait before sending additional queries."
                    },
                    headers={"Retry-After": "60"},
                )

            response: Response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            return response
        finally:
            current_user_id.reset(user_token_ctx)
            bq_user_token.reset(oauth_token_ctx)
            looker_user_token.reset(looker_token_ctx)


def screen_prompt_with_model_armor(
    user_prompt: str,
    cfg: Settings = settings,
    user_google_access_token: Optional[str] = None,
) -> dict[str, Any]:
    """Screen a user prompt for prompt injection, jailbreaks, and sensitive data leakage."""
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(user_prompt):
            raise PromptSecurityViolationError(
                "Prompt blocked by security policy: potential instruction override detected."
            )

    if not cfg.enable_model_armor or not cfg.model_armor_template_name:
        return {"sanitization_result": "CLEAN", "source": "local_heuristics"}

    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    if not credentials.valid:
        credentials.refresh(GoogleAuthRequest())
    token = user_google_access_token or bq_user_token.get() or credentials.token or ""
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    url = f"https://modelarmor.googleapis.com/v1/{cfg.model_armor_template_name}:sanitizeUserPrompt"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            url,
            headers=headers,
            json={"userPromptData": {"text": user_prompt}},
        )
        resp.raise_for_status()
        body = resp.json()

    filter_match_state = (
        body.get("sanitizationResult", {}).get("filterMatchState", "NO_MATCH_FOUND")
    )
    if filter_match_state == "MATCH_FOUND":
        raise PromptSecurityViolationError(
            "Prompt blocked by Google Cloud Model Armor safety policy."
        )
    return {"sanitization_result": filter_match_state, "source": "model_armor"}
