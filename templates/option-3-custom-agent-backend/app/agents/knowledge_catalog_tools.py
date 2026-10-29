"""Google Cloud Knowledge Catalog (Dataplex) Native ADK Tools, Dataset Silo Guardrail & SQL Execution for Option 3.

Provides:
1. `_is_permitted()`: Zero-Trust Dataset Silo Guardrail (TDD §6.3.2) filtering Knowledge Catalog
   results against `cfg.parsed_target_datasets` while allowing Business Glossary entries (`@dataplex`).
2. `parse_sql_mapping_rules()`: Extracts standalone `[SQL MAPPING RULE]` blocks (`1. Formula`,
   `2. Mandatory Filter`, `3. Grouping`, `4. Disambiguation`) from Two-Tier Federated Business Glossaries (TDD §6.4.4).
3. `lookup_knowledge_catalog_context`: Calls Knowledge Catalog's `lookupContext` API for up to 10 BigQuery tables and routines.
4. `search_knowledge_catalog_assets`: Runs Natural Language semantic search in Knowledge Catalog and enforces `_is_permitted()`.
5. `discover_and_lookup_knowledge_catalog_context`: Official two-step Discovery Agent tool (`search_entries` -> `lookup_context`).
6. `consult_knowledge_catalog_context_set`: Reads a Knowledge Studio Context Set across the 3-tier hierarchy.
7. `run_sql_query`: Executes read-only BigQuery SQL against Project #2 (`bq_execution_project_id`) with
   pluggable `BQ_AUTH_MODE` (`USER_DELEGATION` via `bq_user_token` vs `SERVICE_ACCOUNT`) and a 45s timeout.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional
import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import httpx

from app.config import Settings, bq_user_token, settings
from app.guardrails.attestation import verify_sql_is_readonly

logger = logging.getLogger(__name__)

DATAPLEX_BASE_URL = "https://dataplex.googleapis.com/v1"

_SQL_MAPPING_RULE_RE = re.compile(
    r"\[SQL MAPPING RULE\](.*?)(?:\n\n|\Z)", re.IGNORECASE | re.DOTALL
)


def _get_adc_bearer_token() -> str:
    """Acquire a Google Cloud OAuth2 Bearer token from ContextVar (when USER_DELEGATION) or ADC."""
    user_token = bq_user_token.get() if settings.bq_auth_mode == "USER_DELEGATION" else None
    if user_token:
        clean = user_token.strip()
        if clean.lower().startswith("bearer "):
            clean = clean[7:].strip()
        if clean:
            return clean
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    if not credentials.valid:
        credentials.refresh(GoogleAuthRequest())
    return credentials.token or ""


def _is_permitted(resource_name: str, cfg: Settings = settings) -> bool:
    """Zero-Trust Dataset Silo Guardrail (TDD §6.3.2).

    1. Always allow Business Glossary entries (`entryGroups/@dataplex`, `/glossaries/`) and Context Sets.
    2. For BigQuery technical assets (`/datasets/`), only permit entries belonging to `cfg.parsed_target_datasets`.
    """
    if not resource_name:
        return False
    if "entryGroups/@dataplex" in resource_name or "/glossaries/" in resource_name:
        return True
    target_datasets = cfg.parsed_target_datasets
    if not target_datasets:
        return True
    if "/datasets/" in resource_name:
        return any(
            f"/datasets/{ds}/" in resource_name or resource_name.endswith(f"/datasets/{ds}")
            for ds in target_datasets
        )
    if "." in resource_name and "/" not in resource_name:
        parts = resource_name.replace("`", "").split(".")
        if len(parts) >= 2:
            return parts[1] in target_datasets
    return True


def parse_sql_mapping_rules(entries: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Extract `[SQL MAPPING RULE]` blocks from Two-Tier Federated Business Glossary term descriptions (TDD §6.4.4)."""
    rules: list[dict[str, str]] = []
    for entry in entries:
        desc = entry.get("description", "") or ""
        if "[SQL MAPPING RULE]" in desc:
            match = _SQL_MAPPING_RULE_RE.search(desc)
            rule_body = match.group(1).strip() if match else desc
            rules.append(
                {
                    "term": entry.get("display_name") or entry.get("name", ""),
                    "resource_name": entry.get("name", ""),
                    "sql_mapping_rule": rule_body,
                }
            )
    return rules


def _serialize_bq_row(row_mapping: Any) -> dict[str, Any]:
    """Convert BigQuery Row values (datetime, date, Decimal) into JSON-serializable primitives."""
    import datetime
    import decimal

    clean: dict[str, Any] = {}
    for k, v in dict(row_mapping.items()).items():
        if isinstance(v, (datetime.date, datetime.datetime)):
            clean[k] = v.isoformat()
        elif isinstance(v, decimal.Decimal):
            clean[k] = float(v)
        else:
            clean[k] = v
    return clean


def _get_bq_client(cfg: Settings = settings) -> Any:
    """Create a BigQuery client against `effective_execution_project_id` honoring `bq_auth_mode`."""
    from google.cloud import bigquery  # type: ignore

    creds = None
    token = bq_user_token.get()
    if cfg.bq_auth_mode == "USER_DELEGATION" and token:
        from google.oauth2.credentials import Credentials  # type: ignore

        raw_token = token[7:].strip() if token.lower().startswith("bearer ") else token.strip()
        creds = Credentials(token=raw_token)

    return bigquery.Client(
        project=cfg.effective_execution_project_id,
        credentials=creds,
    )


def list_bigquery_tables(
    dataset_id: str = "bigquery-public-data.thelook_ecommerce",
) -> dict[str, Any]:
    """List tables inside a permitted BigQuery dataset (e.g., 'bigquery-public-data.thelook_ecommerce').

    Args:
        dataset_id: Dataset identifier in 'project.dataset' or 'dataset' format.
    """
    clean_ds = dataset_id.replace("`", "").strip()
    if "." not in clean_ds:
        clean_ds = f"{settings.effective_data_project_id}.{clean_ds}"
    if not _is_permitted(f"{clean_ds}._check", settings):
        return {
            "status": "error",
            "error": f"Dataset '{clean_ds}' is outside permitted target_datasets ({settings.parsed_target_datasets}).",
        }
    try:
        client = _get_bq_client(settings)
        tables = [t.table_id for t in client.list_tables(clean_ds)]
        return {
            "status": "success",
            "dataset": clean_ds,
            "tables": tables,
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def get_bigquery_table_schema(table_fqn: str) -> dict[str, Any]:
    """Retrieve column names, data types, and descriptions for a permitted BigQuery table.

    Args:
        table_fqn: Fully-qualified BigQuery table name ('project.dataset.table', e.g. 'bigquery-public-data.thelook_ecommerce.order_items').
    """
    clean_fqn = table_fqn.replace("`", "").strip()
    if not _is_permitted(clean_fqn, settings):
        return {
            "status": "error",
            "error": f"Table '{clean_fqn}' is outside permitted target_datasets ({settings.parsed_target_datasets}).",
        }
    try:
        client = _get_bq_client(settings)
        table = client.get_table(clean_fqn)
        columns = [
            {
                "name": field.name,
                "type": field.field_type,
                "mode": field.mode,
                "description": field.description or "",
            }
            for field in table.schema
        ]
        return {
            "status": "success",
            "table_fqn": clean_fqn,
            "num_rows": table.num_rows,
            "columns": columns,
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def run_sql_query(
    sql: str,
) -> dict[str, Any]:
    """Execute a read-only BigQuery SQL query against `effective_execution_project_id` with a 45-second timeout (TDD §4.2, §9.2).

    Honors `settings.bq_auth_mode`:
      - `USER_DELEGATION`: Executes with the caller's OAuth token (`bq_user_token`) so BigQuery RLS/CLS policies apply.
      - `SERVICE_ACCOUNT`: Executes with the Cloud Run service account credentials.
    """
    cfg = settings
    normalized_sql = verify_sql_is_readonly(sql)
    from google.cloud import bigquery  # type: ignore

    client = _get_bq_client(cfg)
    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=cfg.bq_max_bytes_billed,
    )
    query_job = client.query(normalized_sql, job_config=job_config)
    all_rows = [_serialize_bq_row(row) for row in query_job.result(timeout=cfg.bq_query_timeout_seconds)]
    return {
        "rows": all_rows[:100],
        "row_count": len(all_rows),
        "normalized_sql": normalized_sql,
        "execution_project": cfg.effective_execution_project_id,
        "auth_mode": cfg.bq_auth_mode,
        "total_bytes_processed": query_job.total_bytes_processed or 0,
    }


def build_bigquery_entry_names_from_fqns(
    table_fqns: list[str],
    location: str = "us",
    routine_fqns: Optional[list[str]] = None,
) -> list[str]:
    """Convert BigQuery FQNs (`project.dataset.table`, `project.dataset`), Looker FQNs (`looker_core:...`), or `projects/.../entries/...` URIs into Knowledge Catalog entry URIs (max 10)."""
    resources: list[str] = []
    for fqn in table_fqns:
        clean = fqn.replace("`", "").strip()
        if clean.startswith("projects/") and "/entries/" in clean:
            resources.append(clean)
            continue
        if clean.startswith("looker_core:"):
            # e.g. looker_core:explore:proj.loc.inst.lookml_proj.model.explore
            prefix_parts = clean.split(":", 2)
            if len(prefix_parts) == 3:
                subtype = prefix_parts[1]
                dot_parts = prefix_parts[2].split(".")
                if subtype in ("explore", "view") and len(dot_parts) >= 6:
                    proj, loc, inst, lkml_proj, model, item_id = dot_parts[:6]
                    plural = "explores" if subtype == "explore" else "views"
                    resources.append(
                        f"projects/{proj}/locations/{loc}/entryGroups/@looker/entries/"
                        f"looker.googleapis.com/projects/{proj}/locations/{loc}/instances/{inst}/"
                        f"lookml_projects/{lkml_proj}/models/{model}/{plural}/{item_id}"
                    )
                    continue
                if subtype == "dashboard_element" and len(dot_parts) >= 5:
                    proj, loc, inst, dash_id, el_id = dot_parts[:5]
                    resources.append(
                        f"projects/{proj}/locations/{loc}/entryGroups/@looker/entries/"
                        f"looker.googleapis.com/projects/{proj}/locations/{loc}/instances/{inst}/"
                        f"dashboards/{dash_id}/dashboard_elements/{el_id}"
                    )
                    continue
        parts = [p.strip() for p in clean.split(".") if p.strip()]
        if len(parts) == 3:
            proj, dataset, table = parts
            resources.append(
                f"projects/{proj}/locations/{location}/entryGroups/@bigquery/entries/"
                f"bigquery.googleapis.com/projects/{proj}/datasets/{dataset}/tables/{table}"
            )
        elif len(parts) == 2:
            proj, dataset = parts
            resources.append(
                f"projects/{proj}/locations/{location}/entryGroups/@bigquery/entries/"
                f"bigquery.googleapis.com/projects/{proj}/datasets/{dataset}"
            )
        else:
            raise ValueError(
                f"Invalid BigQuery or Looker FQN '{fqn}'. Expected 'project.dataset.table', 'project.dataset', 'looker_core:...', or full entry resource URI."
            )
    for fqn in routine_fqns or []:
        parts = [p.strip() for p in fqn.replace("`", "").split(".") if p.strip()]
        if len(parts) != 3:
            raise ValueError(
                f"Invalid BigQuery routine FQN '{fqn}'. Expected 'project.dataset.routine'."
            )
        proj, dataset, routine = parts
        resources.append(
            f"projects/{proj}/locations/{location}/entryGroups/@bigquery/entries/"
            f"bigquery.googleapis.com/projects/{proj}/datasets/{dataset}/routines/{routine}"
        )
    return resources[:10]


def _extract_entry_location(resource_uri: str, default_loc: str) -> str:
    """Extract `/locations/{loc}/entryGroups/` from a Knowledge Catalog entry URI."""
    match = re.search(r"/locations/([^/]+)/entryGroups/", resource_uri)
    return match.group(1) if match else default_loc


def _lookup_context_for_entry_names(
    resources: list[str],
    location: str,
    budget: int,
    output_format: str = "yaml",
    view: str = "STANDARD",
    all_schema_fields: bool = False,
    cfg: Settings = settings,
) -> dict[str, Any]:
    """Call Knowledge Catalog `lookupContext` via Python SDK or REST fallback for up to 10 permitted entry URIs.

    Automatically groups entry URIs by their embedded `/locations/{loc}/entryGroups/` region
    (e.g., `europe-west4` for Looker `@looker` entries, `us` or `us-central1` for BigQuery `@bigquery` entries)
    so cross-region Looker + BigQuery context lookup succeeds seamlessly.
    """
    permitted_resources = [r for r in resources if _is_permitted(r, cfg)][:10]
    normalized_view = (view or "STANDARD").strip().upper()
    if normalized_view not in ("BASIC", "STANDARD"):
        normalized_view = "STANDARD"
    if not permitted_resources:
        return {
            "context": "",
            "resources": [],
            "format": output_format,
            "view": normalized_view,
            "all_schema_fields": all_schema_fields,
        }

    options: dict[str, str] = {
        "format": output_format,
        "context_budget": str(budget),
        "view": normalized_view,
    }
    if all_schema_fields:
        options["all_schema_fields"] = "true"

    from app.core.cache import knowledge_catalog_cache

    cache_key = (
        f"lookup:{cfg.gcp_project_id}:{location}:{output_format}:{budget}:"
        f"{normalized_view}:{all_schema_fields}:{','.join(permitted_resources)}"
    )
    if cfg.knowledge_catalog_cache_ttl_seconds > 0:
        cached = knowledge_catalog_cache.get(cache_key)
        if cached is not None:
            return {**cached, "cached": True}

    grouped_by_loc: dict[str, list[str]] = {}
    for res_uri in permitted_resources:
        loc_key = _extract_entry_location(res_uri, location or cfg.knowledge_catalog_location)
        grouped_by_loc.setdefault(loc_key, []).append(res_uri)

    combined_contexts: list[str] = []
    token = _get_adc_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=30.0) as http_client:
        for loc_key, loc_resources in grouped_by_loc.items():
            url = f"{DATAPLEX_BASE_URL}/projects/{cfg.gcp_project_id}/locations/{loc_key}:lookupContext"
            resp = http_client.post(
                url,
                headers=headers,
                json={"resources": loc_resources, "options": options},
            )
            if resp.status_code == 200:
                ctx_str = resp.json().get("context", "")
                if ctx_str:
                    combined_contexts.append(ctx_str)
            else:
                logger.debug(
                    "lookupContext in %s returned %s: %s",
                    loc_key,
                    resp.status_code,
                    resp.text[:300],
                )

    result = {
        "context": "\n".join(combined_contexts),
        "resources": permitted_resources,
        "format": output_format,
        "context_budget": budget,
        "view": normalized_view,
        "all_schema_fields": all_schema_fields,
    }
    if cfg.knowledge_catalog_cache_ttl_seconds > 0 and result["context"]:
        knowledge_catalog_cache.set(
            cache_key, result, ttl_seconds=cfg.knowledge_catalog_cache_ttl_seconds
        )
    return result


def lookup_knowledge_catalog_context(
    table_fqns: list[str],
    routine_fqns_csv: str = "",
    location: str = "",
    context_budget: int = 0,
    output_format: str = "yaml",
    view: str = "STANDARD",
    all_schema_fields: bool = False,
) -> dict[str, Any]:
    """Retrieve LLM-ready active context from Google Cloud Knowledge Catalog (`lookupContext`).

    Args:
        table_fqns: Up to 10 BigQuery table FQNs ('project.dataset.table'), dataset FQNs ('project.dataset'), or entry URIs.
        routine_fqns_csv: Optional comma-separated BigQuery routine FQNs ('project.dataset.routine').
        location: Optional Knowledge Catalog region override (defaults to settings.knowledge_catalog_location).
        context_budget: Optional token budget override (defaults to settings.knowledge_catalog_context_budget).
        output_format: Output format ('yaml' or 'xml').
        view: Context depth ('STANDARD' for joins/glossary/golden-queries, or 'BASIC' for schema/overview/guidelines).
        all_schema_fields: When True, includes all schema columns regardless of token budget.
    """
    cfg = settings
    loc = location or cfg.knowledge_catalog_location
    budget = context_budget or cfg.knowledge_catalog_context_budget
    routine_list = [r.strip() for r in routine_fqns_csv.split(",") if r.strip()] if routine_fqns_csv else None
    resources = build_bigquery_entry_names_from_fqns(
        table_fqns=table_fqns,
        location=loc,
        routine_fqns=routine_list,
    )
    return _lookup_context_for_entry_names(
        resources=resources,
        location=loc,
        budget=budget,
        output_format=output_format,
        view=view,
        all_schema_fields=all_schema_fields,
        cfg=cfg,
    )


def search_knowledge_catalog_assets(
    query: str,
    page_size: int = 10,
) -> dict[str, Any]:
    """Search Google Cloud Knowledge Catalog for BigQuery tables, Looker Explores, or Business Glossary terms."""
    cfg = settings
    catalog_proj = cfg.gcp_project_id
    try:
        from google.cloud import dataplex_v1  # type: ignore

        if hasattr(dataplex_v1, "CatalogServiceClient"):
            client = dataplex_v1.CatalogServiceClient()
            response = client.search_entries(
                request={
                    "name": f"projects/{catalog_proj}/locations/global",
                    "query": query,
                    "page_size": page_size,
                    "semantic_search": True,
                }
            )
            sdk_assets: list[dict[str, str]] = []
            for res in response.results:
                entry = getattr(res, "dataplex_entry", None)
                if not entry:
                    continue
                entry_name = getattr(entry, "name", "")
                if not _is_permitted(entry_name, cfg):
                    continue
                entry_source = getattr(entry, "entry_source", None)
                sdk_assets.append(
                    {
                        "name": entry_name,
                        "fully_qualified_name": getattr(entry, "fully_qualified_name", ""),
                        "display_name": getattr(entry_source, "display_name", "") if entry_source else "",
                        "description": getattr(entry_source, "description", "") if entry_source else "",
                        "system": getattr(entry_source, "system", "") if entry_source else "",
                        "location": getattr(entry_source, "location", "") if entry_source else "",
                    }
                )
            return {
                "assets": sdk_assets,
                "sql_mapping_rules": parse_sql_mapping_rules(sdk_assets),
                "count": len(sdk_assets),
            }
    except Exception as sdk_exc:
        logger.debug("Falling back to Knowledge Catalog REST searchEntries: %s", sdk_exc)

    token = _get_adc_bearer_token()
    url = f"{DATAPLEX_BASE_URL}/projects/{catalog_proj}/locations/global:searchEntries"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    params: dict[str, Any] = {
        "query": query,
        "pageSize": page_size,
        "scope": f"projects/{catalog_proj}",
        "semanticSearch": True,
    }
    with httpx.Client(timeout=30.0) as http_client:
        resp = http_client.post(url, headers=headers, params=params)
        resp.raise_for_status()
        body = resp.json()

    assets: list[dict[str, str]] = []
    for item in body.get("results", []):
        entry = item.get("dataplexEntry", {})
        entry_name = entry.get("name", "")
        if not _is_permitted(entry_name, cfg):
            continue
        entry_source = entry.get("entrySource", {})
        assets.append(
            {
                "name": entry_name,
                "fully_qualified_name": entry.get("fullyQualifiedName", ""),
                "display_name": entry_source.get("displayName", ""),
                "description": entry_source.get("description", ""),
                "system": entry_source.get("system", ""),
                "location": entry_source.get("location", ""),
            }
        )
    return {
        "assets": assets,
        "sql_mapping_rules": parse_sql_mapping_rules(assets),
        "count": len(assets),
    }


def discover_and_lookup_knowledge_catalog_context(
    query: str,
    page_size: int = 10,
    location: str = "",
    context_budget: int = 0,
    output_format: str = "yaml",
    view: str = "STANDARD",
    all_schema_fields: bool = False,
) -> dict[str, Any]:
    """Two-step Discovery Agent tool (`search_entries` with `semantic_search=True` -> `lookup_context`)."""
    cfg = settings
    loc = location or cfg.knowledge_catalog_location
    budget = context_budget or cfg.knowledge_catalog_context_budget
    search_res = search_knowledge_catalog_assets(
        query=query,
        page_size=page_size,
    )
    assets = search_res.get("assets", [])
    entry_names = [a["name"] for a in assets if a.get("name")][:10]
    context_res: dict[str, Any] = {}
    try:
        context_res = _lookup_context_for_entry_names(
            resources=entry_names,
            location=loc,
            budget=budget,
            output_format=output_format,
            view=view,
            all_schema_fields=all_schema_fields,
            cfg=cfg,
        )
    except Exception as exc:
        logger.debug("lookupContext skipped or unsupported for entry types: %s", exc)
    return {
        "query": query,
        "discovered_assets": assets,
        "sql_mapping_rules": search_res.get("sql_mapping_rules", []),
        "resources": entry_names,
        "context": context_res.get("context", ""),
        "format": output_format,
        "context_budget": budget,
        "view": context_res.get("view", view),
        "all_schema_fields": all_schema_fields,
    }


def consult_knowledge_catalog_context_set(
    context_set_id: str = "",
    location: str = "",
) -> dict[str, Any]:
    """Consult a Knowledge Studio Context Set (`EntryGroup` with `type="context-set"`)."""
    cfg = settings
    target_set = context_set_id or cfg.knowledge_catalog_context_set_id
    if not target_set:
        return {
            "error": "No context_set_id provided and KNOWLEDGE_CATALOG_CONTEXT_SET_ID is not set."
        }
    loc = location or cfg.knowledge_catalog_location
    if target_set.startswith("projects/") and "/entryGroups/" in target_set:
        parent = target_set
    else:
        short_set_id = target_set.rsplit("/", 1)[-1] if "/" in target_set else target_set
        parent = f"projects/{cfg.gcp_project_id}/locations/{loc}/entryGroups/{short_set_id}"

    tiers: dict[str, list[dict[str, Any]]] = {
        "tier_1_query_templates": [],
        "tier_2_semantic_models": [],
        "tier_3_concepts": [],
        "tier_3_documents": [],
        "other_entries": [],
    }

    def _classify(entry_dict: dict[str, Any]) -> None:
        name = entry_dict.get("name", "")
        entry_id = name.rsplit("/", 1)[-1]
        if entry_id.startswith("query-templates_"):
            tiers["tier_1_query_templates"].append(entry_dict)
        elif entry_id.startswith("semantic-models_"):
            tiers["tier_2_semantic_models"].append(entry_dict)
        elif entry_id.startswith("concepts_"):
            tiers["tier_3_concepts"].append(entry_dict)
        elif entry_id.startswith("documents_"):
            tiers["tier_3_documents"].append(entry_dict)
        else:
            tiers["other_entries"].append(entry_dict)

    try:
        from google.cloud import dataplex_v1  # type: ignore
        from google.protobuf.json_format import MessageToDict  # type: ignore

        if hasattr(dataplex_v1, "CatalogServiceClient"):
            client = dataplex_v1.CatalogServiceClient()
            for item in client.list_entries(request={"parent": parent}):
                full_entry = client.get_entry(
                    request={"name": item.name, "view": dataplex_v1.EntryView.ALL}
                )
                _classify(MessageToDict(full_entry._pb))
            return {
                "context_set_entry_group": parent,
                "consultation_order": [
                    "tier_1_query_templates",
                    "tier_2_semantic_models",
                    "tier_3_concepts",
                    "tier_3_documents",
                ],
                **tiers,
            }
    except Exception as sdk_exc:
        logger.debug("Falling back to Knowledge Catalog REST listEntries for Context Set: %s", sdk_exc)

    token = _get_adc_bearer_token()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    with httpx.Client(timeout=30.0) as http_client:
        resp = http_client.get(f"{DATAPLEX_BASE_URL}/{parent}/entries", headers=headers)
        resp.raise_for_status()
        for summary in resp.json().get("entries", []):
            entry_name = summary.get("name", "")
            if not entry_name:
                continue
            detail_resp = http_client.get(
                f"{DATAPLEX_BASE_URL}/{entry_name}",
                headers=headers,
                params={"view": "ALL"},
            )
            if detail_resp.status_code == 200:
                _classify(detail_resp.json())
            else:
                _classify(summary)

    return {
        "context_set_entry_group": parent,
        "consultation_order": [
            "tier_1_query_templates",
            "tier_2_semantic_models",
            "tier_3_concepts",
            "tier_3_documents",
        ],
        **tiers,
    }
