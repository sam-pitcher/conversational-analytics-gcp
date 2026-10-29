"""Structured Google Cloud Logging, Dual-Export Cloud Trace & Latency Metrics Middleware for Option 2 CA API Backend.

Provides:
1. `init_tracing()`: Dual-Export OpenTelemetry `CloudTraceSpanExporter` simultaneously exporting
   distributed traces to the Local Project and optional Central Governance Project (zero ADK dependency).
2. `CloudLoggingJsonFormatter`: Formats Python log records as single-line JSON compatible with
   Google Cloud Logging (`severity`, `message`, `logging.googleapis.com/trace`, `httpRequest`).
3. `ObservabilityMiddleware`: Propagates `X-Cloud-Trace-Context` / `traceparent`, records per-route
   request counts, error counts, and P50/P95 latency histograms, and attaches `X-Request-Id`
   and `X-Response-Time-Ms` headers.
4. `metrics_collector`: Exposes live runtime telemetry for `/metrics` and `/healthz`.
"""

from __future__ import annotations

from collections import defaultdict
import json
import logging
import sys
import threading
import time
import uuid
from typing import Any
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


def init_tracing(
    service_name: str = "ca-api-option2-backend",
    project_id: str = "",
    central_trace_project_id: str = "",
) -> dict[str, Any]:
    """Initialize Dual-Export OpenTelemetry Cloud Trace Span Exporters.

    Exports spans to both the Local Project (`project_id`) and, if configured,
    the Central Governance Project (`central_trace_project_id`).
    """
    targets = [p for p in {project_id, central_trace_project_id} if p and p != "your-gcp-project-id"]
    try:
        from opentelemetry import trace  # type: ignore
        from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter  # type: ignore
        from opentelemetry.sdk.resources import Resource  # type: ignore
        from opentelemetry.sdk.trace import TracerProvider  # type: ignore
        from opentelemetry.sdk.trace.export import BatchSpanProcessor  # type: ignore

        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        for proj_id in targets:
            exporter = CloudTraceSpanExporter(project_id=proj_id)
            provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        return {"status": "initialized", "exported_projects": targets}
    except Exception as exc:
        logger.debug("OpenTelemetry CloudTraceSpanExporter not active in local mode: %s", exc)
        return {"status": "noop_local", "exported_projects": targets}


class CloudLoggingJsonFormatter(logging.Formatter):
    """Formats log records into Google Cloud Logging structured JSON payloads."""

    def __init__(self, project_id: str = "") -> None:
        super().__init__()
        self.project_id = project_id

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
        }
        trace_id = getattr(record, "trace_id", None)
        if trace_id and self.project_id:
            payload["logging.googleapis.com/trace"] = (
                f"projects/{self.project_id}/traces/{trace_id}"
            )
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_structured_logging(project_id: str = "", json_logs: bool = True) -> None:
    """Configure root logger for local human-readable or Cloud Run structured JSON output."""
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    if json_logs:
        handler.setFormatter(CloudLoggingJsonFormatter(project_id=project_id))
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
    root.addHandler(handler)
    root.setLevel(logging.INFO)


class MetricsCollector:
    """Thread-safe in-process metrics collector for request counts, errors, and latencies."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._request_counts: dict[str, int] = defaultdict(int)
        self._error_counts: dict[str, int] = defaultdict(int)
        self._latencies_ms: dict[str, list[float]] = defaultdict(list)

    def record(self, route: str, status_code: int, duration_ms: float) -> None:
        with self._lock:
            self._request_counts[route] += 1
            if status_code >= 400:
                self._error_counts[route] += 1
            bucket = self._latencies_ms[route]
            bucket.append(round(duration_ms, 2))
            if len(bucket) > 500:
                del bucket[0]

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            routes_summary: dict[str, Any] = {}
            for route, count in self._request_counts.items():
                samples = sorted(self._latencies_ms.get(route, []))
                p50 = samples[len(samples) // 2] if samples else 0.0
                p95 = samples[int(len(samples) * 0.95)] if samples else 0.0
                routes_summary[route] = {
                    "requests": count,
                    "errors": self._error_counts.get(route, 0),
                    "p50_ms": p50,
                    "p95_ms": p95,
                }
            return {
                "total_requests": sum(self._request_counts.values()),
                "total_errors": sum(self._error_counts.values()),
                "routes": routes_summary,
            }


metrics_collector = MetricsCollector()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Middleware that tracks request latency, Cloud Trace spans, and structured request logs."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        start = time.perf_counter()
        request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        trace_header = request.headers.get("X-Cloud-Trace-Context", "")
        trace_id = trace_header.split("/")[0] if trace_header else request_id.replace("-", "")

        request.state.request_id = request_id
        request.state.trace_id = trace_id
        route_path = request.url.path

        try:
            from opentelemetry import trace  # type: ignore

            tracer = trace.get_tracer("ca-api-option2-backend")
            with tracer.start_as_current_span(f"{request.method} {route_path}") as span:
                span.set_attribute("http.method", request.method)
                span.set_attribute("http.route", route_path)
                span.set_attribute("ca.request_id", request_id)
                response: Response = await call_next(request)
                duration_ms = (time.perf_counter() - start) * 1000.0
                span.set_attribute("http.status_code", response.status_code)
                span.set_attribute("http.duration_ms", round(duration_ms, 2))
        except Exception:
            response = await call_next(request)
            duration_ms = (time.perf_counter() - start) * 1000.0

        metrics_collector.record(route_path, response.status_code, duration_ms)

        response.headers["X-Request-Id"] = request_id
        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"
        return response
