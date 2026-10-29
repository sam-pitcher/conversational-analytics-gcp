"""Looker Semantic Layer SDK / REST Tools and Vega-Lite Chart Generator for Option 3 (`looker_agent`).

Supports three Looker authentication modes seamlessly:
1. Per-User OAuth Token (`X-Looker-Token` header via `looker_user_token` ContextVar or `LOOKER_ACCESS_TOKEN` in `.env`).
2. Looker API3 Credentials (`LOOKER_CLIENT_ID` + `LOOKER_CLIENT_SECRET` in `.env` via `/api/4.0/login`).
3. Official `looker_sdk.init40()` when `LOOKERSDK_BASE_URL`, `LOOKERSDK_CLIENT_ID`, and `LOOKERSDK_CLIENT_SECRET` are set.
"""

from __future__ import annotations

import datetime
import json
import os
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from google.cloud import bigquery
import httpx

try:
    import looker_sdk
except ImportError:
    looker_sdk = None

from app.config import looker_user_token, settings

load_dotenv()

PROJECT_ID = os.getenv("GCP_PROJECT_ID") or os.getenv("PROJECT_ID") or settings.gcp_project_id
LOCATION = os.getenv("GCP_LOCATION") or os.getenv("LOCATION", "us-central1")
MODEL_NAME = os.getenv("GEMINI_MODEL") or os.getenv("MODEL", "gemini-2.5-pro")

_CACHED_LOOKER_TOKEN: Optional[str] = None


def _get_looker_base_url() -> str:
    base = (
        settings.looker_instance_uri
        or os.getenv("LOOKER_INSTANCE_URI", "")
        or os.getenv("LOOKERSDK_BASE_URL", "")
    ).rstrip("/")
    if not base:
        raise ValueError(
            "Looker instance URI is not configured. Set LOOKER_INSTANCE_URI in .env."
        )
    return f"{base}/api/4.0"


def _resolve_looker_token(http_client: httpx.Client) -> str:
    """Resolve Looker access token from `X-Looker-Token` ContextVar, `.env` `LOOKER_ACCESS_TOKEN`, or API3 login."""
    global _CACHED_LOOKER_TOKEN
    ctx_token = looker_user_token.get()
    if ctx_token:
        return ctx_token.removeprefix("Bearer ").removeprefix("token ").strip()

    env_token = settings.looker_access_token or os.getenv("LOOKER_ACCESS_TOKEN", "")
    if env_token:
        return env_token.removeprefix("Bearer ").removeprefix("token ").strip()

    if _CACHED_LOOKER_TOKEN:
        return _CACHED_LOOKER_TOKEN

    client_id = settings.looker_client_id or os.getenv("LOOKER_CLIENT_ID") or os.getenv("LOOKERSDK_CLIENT_ID")
    client_secret = (
        settings.looker_client_secret
        or os.getenv("LOOKER_CLIENT_SECRET")
        or os.getenv("LOOKERSDK_CLIENT_SECRET")
    )
    if not client_id or not client_secret:
        raise ValueError(
            "Looker credentials missing: pass `X-Looker-Token` header, set `LOOKER_ACCESS_TOKEN`, "
            "or configure `LOOKER_CLIENT_ID` and `LOOKER_CLIENT_SECRET` in `.env`."
        )

    base_api = _get_looker_base_url()
    resp = http_client.post(
        f"{base_api}/login",
        data={"client_id": client_id, "client_secret": client_secret},
    )
    resp.raise_for_status()
    _CACHED_LOOKER_TOKEN = resp.json()["access_token"]
    return _CACHED_LOOKER_TOKEN


def _looker_api_request(
    method: str,
    path: str,
    params: Optional[dict[str, Any]] = None,
    json_body: Optional[dict[str, Any]] = None,
) -> Any:
    """Execute a synchronous Looker 4.0 REST API call using `httpx`."""
    base_api = _get_looker_base_url()
    with httpx.Client(timeout=60.0) as client:
        token = _resolve_looker_token(client)
        resp = client.request(
            method=method,
            url=f"{base_api}/{path.lstrip('/')}",
            headers={
                "Authorization": f"token {token}",
                "Content-Type": "application/json",
            },
            params=params,
            json=json_body,
        )
        resp.raise_for_status()
        if resp.status_code == 204 or not resp.content:
            return {}
        return resp.json()


def say_hello(name: Optional[str] = None) -> str:
    """Provide a simple greeting."""
    if name:
        return f"Hello, {name}!"
    return "Hello there!"


# --- BigQuery Helper Tool ---


def run_bigquery_sql(sql_query: str) -> dict[str, Any]:
    """Execute a read-only GoogleSQL query against BigQuery.

    Args:
        sql_query: A valid Standard SQL SELECT query.
    """
    forbidden = ["DROP", "DELETE", "UPDATE", "INSERT", "ALTER", "GRANT"]
    if any(op in sql_query.upper() for op in forbidden):
        return {
            "status": "error",
            "error_message": "Security Violation: This agent is read-only.",
        }

    try:
        client = bigquery.Client(project=settings.effective_execution_project_id)
        query_job = client.query(sql_query)
        results = list(query_job.result(timeout=settings.bq_query_timeout_seconds))
        if not results:
            return {
                "status": "success",
                "result": "Query executed successfully but returned 0 rows.",
            }

        rows = []
        for row in results[:20]:
            row_dict = dict(row)
            for key, value in row_dict.items():
                if isinstance(value, (datetime.date, datetime.datetime)):
                    row_dict[key] = value.isoformat()
            rows.append(row_dict)

        return {"status": "success", "result": rows}
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


# --- Looker Semantic Layer Tools ---


def list_lookml_models() -> dict[str, Any]:
    """List all LookML models available on the configured Looker instance."""
    try:
        models = _looker_api_request("GET", "/lookml_models", params={"fields": "name,label,project_name"})
        return {
            "status": "success",
            "models": [m.get("name") for m in models if isinstance(m, dict) and m.get("name")],
        }
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def get_model_explores(model_name: str) -> dict[str, Any]:
    """List all Explores within a specific LookML model.

    Args:
        model_name: The name of the LookML model (e.g., 'intermediate_ecomm').
    """
    try:
        model = _looker_api_request(
            "GET",
            f"/lookml_models/{model_name}",
            params={"fields": "name,explores"},
        )
        explores = model.get("explores") or []
        return {
            "status": "success",
            "model": model_name,
            "explores": [
                {
                    "name": e.get("name"),
                    "label": e.get("label"),
                    "description": e.get("description"),
                }
                for e in explores
                if isinstance(e, dict) and not e.get("hidden")
            ],
        }
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def get_explore_metadata(model_name: str, explore_name: str) -> dict[str, Any]:
    """Retrieve the dimensions and measures for a specific LookML Explore.

    Args:
        model_name: The name of the LookML model (e.g., 'intermediate_ecomm').
        explore_name: The name of the LookML explore (e.g., 'intermediate_example_ecommerce').
    """
    try:
        explore = _looker_api_request(
            "GET",
            f"/lookml_models/{model_name}/explores/{explore_name}",
            params={
                "fields": "fields(dimensions(name,label,description,type,hidden),measures(name,label,description,type,hidden))"
            },
        )
        fields_obj = explore.get("fields") or {}
        dimensions = [
            {
                "name": d.get("name"),
                "label": d.get("label"),
                "description": d.get("description"),
                "type": d.get("type"),
            }
            for d in (fields_obj.get("dimensions") or [])
            if isinstance(d, dict) and not d.get("hidden")
        ]
        measures = [
            {
                "name": m.get("name"),
                "label": m.get("label"),
                "description": m.get("description"),
                "type": m.get("type"),
            }
            for m in (fields_obj.get("measures") or [])
            if isinstance(m, dict) and not m.get("hidden")
        ]
        return {
            "status": "success",
            "schema": {
                "model": model_name,
                "explore": explore_name,
                "dimensions": dimensions,
                "measures": measures,
            },
        }
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def run_lookml_query(
    model_name: str,
    view_name: str,
    fields: list[str],
    filters_json: str = "{}",
    sorts_csv: str = "",
    limit: int = 100,
) -> dict[str, Any]:
    """Execute a governed inline query against a LookML Explore (`model_name` / `view_name`).

    Args:
        model_name: LookML model name (e.g., 'intermediate_ecomm').
        view_name: LookML explore/view name (e.g., 'intermediate_example_ecommerce').
        fields: List of fully-qualified LookML fields (`view.field_name`).
        filters_json: Optional JSON object string of Looker filter expressions (e.g., '{"orders.status": "Complete"}').
        sorts_csv: Optional comma-separated sort expressions (e.g., 'order_items.total_sale_price desc').
        limit: Maximum number of rows to return (default 100).
    """
    try:
        parsed_filters: dict[str, Any] = {}
        if isinstance(filters_json, dict):
            parsed_filters = filters_json
        elif filters_json and filters_json.strip() not in ("", "{}"):
            parsed_filters = json.loads(filters_json)

        clean_filters = (
            {k.strip("\"' "): str(v).strip("\"'") for k, v in parsed_filters.items()}
            if parsed_filters
            else None
        )
        sorts_list = [s.strip() for s in sorts_csv.split(",") if s.strip()] if sorts_csv else []

        body: dict[str, Any] = {
            "model": model_name,
            "view": view_name,
            "fields": fields,
            "limit": str(limit),
        }
        if clean_filters:
            body["filters"] = clean_filters
        if sorts_list:
            body["sorts"] = sorts_list

        data_detail = _looker_api_request(
            "POST",
            "/queries/run/json_detail",
            json_body=body,
        )
        raw_data = data_detail.get("data", []) if isinstance(data_detail, dict) else []

        simplified_data: list[dict[str, Any]] = []
        for row in raw_data:
            flat_row: dict[str, Any] = {}
            for field_name, cell in row.items():
                if isinstance(cell, dict):
                    flat_row[field_name] = cell.get("value")
                    rendered = cell.get("rendered")
                    if rendered is not None:
                        flat_row[f"{field_name}_rendered"] = rendered
                else:
                    flat_row[field_name] = cell
            simplified_data.append(flat_row)

        fields_metadata: dict[str, str] = {}
        if isinstance(data_detail, dict) and isinstance(data_detail.get("fields"), dict):
            for field_type in ("dimensions", "measures", "table_calculations"):
                for field in data_detail["fields"].get(field_type) or []:
                    if isinstance(field, dict) and field.get("name"):
                        fields_metadata[field["name"]] = (
                            field.get("label_short") or field.get("label") or field["name"]
                        )

        explore_url = (
            f"{settings.looker_instance_uri.rstrip('/')}/explore/{model_name}/{view_name}"
            f"?fields={','.join(fields)}"
            if settings.looker_instance_uri
            else ""
        )

        return {
            "status": "success",
            "model": model_name,
            "explore": view_name,
            "row_count": len(simplified_data),
            "result": simplified_data,
            "fields_metadata": fields_metadata,
            "explore_url": explore_url,
        }
    except Exception as exc:
        return {
            "status": "error",
            "error_message": f"Looker Query Failed: {exc}",
        }


def search_looker_dashboards(title: str = "") -> dict[str, Any]:
    """Search curated Looker dashboards by title."""
    try:
        params: dict[str, Any] = {"fields": "id,title,description,folder"}
        if title:
            params["title"] = f"%{title}%"
        dashboards = _looker_api_request("GET", "/dashboards/search", params=params)
        return {
            "status": "success",
            "dashboards": dashboards[:25] if isinstance(dashboards, list) else [],
        }
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def get_looker_dashboard_details(dashboard_id: str) -> dict[str, Any]:
    """Retrieve tiles and filters for a specific Looker dashboard ID."""
    try:
        dash = _looker_api_request("GET", f"/dashboards/{dashboard_id}")
        elements = [
            {
                "id": el.get("id"),
                "title": el.get("title"),
                "type": el.get("type"),
            }
            for el in (dash.get("dashboard_elements") or [])
            if isinstance(el, dict)
        ]
        return {
            "status": "success",
            "id": dash.get("id"),
            "title": dash.get("title"),
            "description": dash.get("description"),
            "elements": elements,
        }
    except Exception as exc:
        return {"status": "error", "error_message": str(exc)}


def create_chart(
    x_field: str,
    y_field: str,
    categories: list[str],
    values: list[float],
    chart_type: str = "bar",
    title: str = "Data Visualization",
) -> str:
    """Generate a Vega-Lite v5 JSON specification for a chart from category labels and numeric values.

    Args:
        x_field: Axis label for the X-axis (categories).
        y_field: Axis label for the Y-axis (numeric values).
        categories: List of category strings for the X-axis.
        values: List of numeric values corresponding to each category.
        chart_type: Chart mark type ('bar', 'line', 'point', 'area', 'arc').
        title: Chart title.
    """
    vega_mark = chart_type.lower().strip()
    x_type = "temporal" if any(t in x_field.lower() for t in ("date", "time", "year", "month")) else "nominal"
    y_type = "quantitative"

    clean_data = [
        {x_field: str(cat), y_field: float(val)}
        for cat, val in zip(categories, values)
    ]

    spec: dict[str, Any] = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "description": title,
        "title": title,
        "width": "container",
        "height": 300,
        "data": {"values": clean_data},
        "mark": {"type": vega_mark, "tooltip": True},
        "encoding": {
            "x": {
                "field": x_field,
                "type": x_type,
                "axis": {"labelAngle": -45, "title": x_field},
            },
            "y": {
                "field": y_field,
                "type": y_type,
                "axis": {"title": y_field},
            },
            "tooltip": [
                {"field": x_field, "type": x_type},
                {"field": y_field, "type": y_type},
            ],
        },
    }

    if vega_mark == "arc":
        spec["mark"] = {"type": "arc", "innerRadius": 50, "tooltip": True}
        spec["encoding"] = {
            "theta": {"field": y_field, "type": "quantitative"},
            "color": {"field": x_field, "type": "nominal"},
            "tooltip": [
                {"field": x_field, "type": "nominal"},
                {"field": y_field, "type": "quantitative"},
            ],
        }

    return json.dumps(spec)


# Aliases for backward compatibility across root_agent and specialist_agents
explore_looker_models = list_lookml_models
get_looker_explore_schema = get_explore_metadata
run_looker_inline_query = run_lookml_query