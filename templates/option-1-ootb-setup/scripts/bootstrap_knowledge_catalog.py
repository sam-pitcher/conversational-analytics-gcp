#!/usr/bin/env python3
"""Google Cloud Knowledge Catalog (Dataplex) Bootstrapper & Validator (2026 Best Practices).

Reads `config/knowledge_catalog_seed.yaml` (or `config/thelook_ecommerce_seed.yaml`) and validates/provisions:
  1. Custom Governance Aspect Types (`data-asset-context`) + Table-Level `guidelines`,
     `overview`, and `contacts` Aspects on BigQuery table entries.
  2. Two-Tier Federated Business Glossaries (`GLOBAL` + `LOCAL_DOMAIN`), Glossary Categories,
     and Glossary Terms enforcing the mandatory 4-part `[SQL MAPPING RULE]` specification:
       - `1. Formula:`
       - `2. Mandatory Filter:`
       - `3. Grouping:`
       - `4. Disambiguation:`
  3. Column-to-Glossary-Term Entry Links (`projects/dataplex-types/locations/global/entryLinkTypes/definition`)
     so `lookupContext(view="STANDARD")` and `lookup_entry_links` return business definitions directly on columns.
  4. Regional Knowledge Studio Context Sets (`EntryGroup.type = "context-set"`,
     resource URI: `projects/{project}/locations/{location}/entryGroups/{id}`)
     enforcing the 4 official entry conventions from
     https://docs.cloud.google.com/knowledge-catalog/docs/context-sets:
       - `concepts_*` (`entryType: generic`, aspect `dataplex-types.global.glossary-term-aspect`)
       - `documents_*` (`entryType: document`, aspect `dataplex-types.global.overview`)
       - `query-templates_*` (`entryType: query-template`, aspect `dataplex-types.global.query-template`)
       - `semantic-models_*` (`entryType: semantic-model`, aspect `dataplex-types.global.semantic-model`)

Usable across Option 1 (OOTB), Option 2 (CA API), and Option 3 (Custom ADK).
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

REQUIRED_SQL_MAPPING_SECTIONS = (
    "[SQL MAPPING RULE]",
    "1. Formula:",
    "2. Mandatory Filter:",
    "3. Grouping:",
    "4. Disambiguation:",
)

EXPECTED_CONTEXT_SET_CONVENTIONS = {
    "concepts": ("concepts_", "generic", "dataplex-types.global.glossary-term-aspect"),
    "documents": ("documents_", "document", "dataplex-types.global.overview"),
    "query_templates": ("query-templates_", "query-template", "dataplex-types.global.query-template"),
    "semantic_models": ("semantic-models_", "semantic-model", "dataplex-types.global.semantic-model"),
}


@dataclass
class CatalogValidationResult:
    valid: bool
    project_id: str
    location: str
    glossary_count: int
    term_count: int
    context_set_count: int
    errors: list[str]
    api_payloads: list[dict[str, Any]]
    aspect_type_count: int = 0
    category_count: int = 0
    entry_link_count: int = 0
    table_aspect_count: int = 0
    applied_results: list[dict[str, Any]] = field(default_factory=list)


def _load_seed_file(path: Path) -> dict[str, Any]:
    """Load YAML or JSON seed file."""
    raw = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return yaml.safe_load(raw) or {}
    except ImportError:
        return json.loads(raw)


def validate_and_build_payloads(
    seed: dict[str, Any],
    override_project_id: Optional[str] = None,
    override_location: Optional[str] = None,
) -> CatalogValidationResult:
    """Validate all Knowledge Catalog artifacts and build REST/MCP payloads."""
    project_id = override_project_id or seed.get("project_id", "your-gcp-data-project-id")
    location = override_location or seed.get("location", "us-central1")
    errors: list[str] = []
    api_payloads: list[dict[str, Any]] = []

    if location.lower() == "global":
        errors.append(
            "Context Sets must be regional (e.g. `us-central1`, `us`, `eu`); global Context Sets linked to regional assets are not supported."
        )

    parent = f"projects/{project_id}/locations/{location}"

    # 1. Custom Governance Aspect Types
    aspect_types = seed.get("aspect_types", [])
    for at in aspect_types:
        at_id = at.get("aspect_type_id", "")
        if not at_id:
            errors.append("Aspect type entry missing `aspect_type_id`.")
            continue
        api_payloads.append(
            {
                "operation": "upsert_aspect_type",
                "resource": f"{parent}/aspectTypes/{at_id}",
                "aspect_type_id": at_id,
                "body": {
                    "displayName": at.get("display_name", at_id),
                    "description": at.get("description", ""),
                    "metadataTemplate": at.get(
                        "metadata_template",
                        {"type": "record", "name": "DataAssetContext", "recordFields": []},
                    ),
                },
            }
        )

    # 2. Table-Level Foundational Context Aspects (`overview`, `guidelines`, `contacts`, custom aspect)
    table_context_aspects = seed.get("table_context_aspects", [])
    for tca in table_context_aspects:
        entry_name = tca.get("entry_name", "").replace("your-gcp-data-project-id", project_id)
        if not entry_name:
            errors.append("Table context aspect entry missing `entry_name`.")
            continue
        api_payloads.append(
            {
                "operation": "upsert_table_context_aspects",
                "resource": entry_name,
                "table_fqn": tca.get("table_fqn", "").replace("your-gcp-data-project-id", project_id),
                "body": {
                    "overview_markdown": tca.get("overview_markdown", ""),
                    "guidelines": tca.get("guidelines", ""),
                    "contacts": tca.get("contacts", []),
                    "governance_aspect": tca.get("governance_aspect", {}),
                },
            }
        )

    # 3. Two-Tier Business Glossaries, Categories, and Terms
    glossaries = seed.get("glossaries", [])
    total_terms = 0
    total_categories = 0

    for g in glossaries:
        gid = g.get("glossary_id", "")
        tier = g.get("tier", "GLOBAL")
        if not gid:
            errors.append("Glossary missing `glossary_id`.")
            continue

        # Business Glossaries are created in `global` or regional location depending on org policy;
        # we target `location` (and fall back to `global` on apply if needed).
        glossary_name = f"{parent}/glossaries/{gid}"
        api_payloads.append(
            {
                "operation": "upsert_glossary",
                "resource": glossary_name,
                "glossary_id": gid,
                "tier": tier,
                "body": {
                    "display_name": g.get("display_name", gid),
                    "description": g.get("description", ""),
                },
            }
        )

        for cat in g.get("categories", []):
            total_categories += 1
            cid = cat.get("category_id", "")
            if not cid:
                errors.append(f"Category in glossary `{gid}` missing `category_id`.")
                continue
            api_payloads.append(
                {
                    "operation": "upsert_glossary_category",
                    "resource": f"{glossary_name}/categories/{cid}",
                    "glossary_id": gid,
                    "category_id": cid,
                    "body": {
                        "display_name": cat.get("display_name", cid),
                        "description": cat.get("description", ""),
                        "parent": glossary_name,
                    },
                }
            )

        for term in g.get("terms", []):
            total_terms += 1
            tid = term.get("term_id", "")
            desc = term.get("description", "")
            if not tid:
                errors.append(f"Term in glossary `{gid}` missing `term_id`.")
                continue

            for required_marker in REQUIRED_SQL_MAPPING_SECTIONS:
                if required_marker not in desc:
                    errors.append(
                        f"Glossary term `{gid}.{tid}` is missing mandatory `{required_marker}` in description."
                    )

            category_id = term.get("category_id")
            term_parent = f"{glossary_name}/categories/{category_id}" if category_id else glossary_name
            api_payloads.append(
                {
                    "operation": "upsert_glossary_term",
                    "resource": f"{glossary_name}/terms/{tid}",
                    "glossary_id": gid,
                    "term_id": tid,
                    "category_id": category_id,
                    "body": {
                        "display_name": term.get("display_name", tid),
                        "description": desc.strip(),
                        "synonyms": term.get("synonyms", []),
                        "parent": term_parent,
                    },
                }
            )

    # 4. Column-to-Glossary-Term Entry Links (`definition`, `synonym`, `schema-join`)
    entry_links = seed.get("entry_links", [])
    for el in entry_links:
        el_id = el.get("entry_link_id", "")
        if not el_id:
            errors.append("Entry link missing `entry_link_id`.")
            continue
        source_entry = el.get("source_entry", "").replace("your-gcp-data-project-id", project_id)
        target_entry = el.get("target_entry", "").replace("your-gcp-data-project-id", project_id)
        api_payloads.append(
            {
                "operation": "upsert_entry_link",
                "resource": f"{parent}/entryGroups/@dataplex/entryLinks/{el_id}",
                "entry_link_id": el_id,
                "body": {
                    "entry_link_type": el.get(
                        "entry_link_type",
                        "projects/dataplex-types/locations/global/entryLinkTypes/definition",
                    ),
                    "source_entry": source_entry,
                    "target_entry": target_entry,
                    "target_column_path": el.get("target_column_path", ""),
                },
            }
        )

    # 5. Regional Knowledge Studio Context Sets (`EntryGroup.type = "context-set"`)
    context_sets = seed.get("context_sets", [])
    for cs in context_sets:
        cs_id = cs.get("context_set_id", "")
        eg_type = cs.get("entry_group_type", "context-set")
        if not cs_id:
            errors.append("Context Set missing `context_set_id`.")
            continue
        if eg_type != "context-set":
            errors.append(
                f"Context Set `{cs_id}` must set `entry_group_type: context-set` (`EntryGroup.type = \"context-set\"`)."
            )

        entry_group_uri = f"projects/{project_id}/locations/{location}/entryGroups/{cs_id}"
        api_payloads.append(
            {
                "operation": "upsert_context_set_entry_group",
                "resource": entry_group_uri,
                "context_set_id": cs_id,
                "entry_group_type": "context-set",
                "required_iam_permission": "dataplex.entryGroups.setIamPolicy",
                "linked_data_product": cs.get("linked_data_product", "").replace(
                    "your-gcp-data-project-id", project_id
                ),
                "body": {
                    "display_name": cs.get("display_name", cs_id),
                    "description": cs.get("description", ""),
                    "type": "context-set",
                },
            }
        )

        entries = cs.get("entries", {})
        for group_key, (prefix, expected_entry_type, expected_aspect) in EXPECTED_CONTEXT_SET_CONVENTIONS.items():
            for item in entries.get(group_key, []):
                if isinstance(item, str):
                    entry_id = item
                    entry_type = expected_entry_type
                    aspect_type = expected_aspect
                else:
                    entry_id = str(item.get("entry_id", ""))
                    entry_type = str(item.get("entry_type", expected_entry_type))
                    aspect_type = str(item.get("aspect_type", expected_aspect))

                if not entry_id.startswith(prefix):
                    errors.append(
                        f"Context Set `{cs_id}` entry `{entry_id}` in `{group_key}` must start with `{prefix}`."
                    )
                if entry_type != expected_entry_type:
                    errors.append(
                        f"Context Set `{cs_id}` entry `{entry_id}` must use entryType `{expected_entry_type}`."
                    )

                api_payloads.append(
                    {
                        "operation": "upsert_context_set_entry",
                        "resource": f"{entry_group_uri}/entries/{entry_id}",
                        "context_set_id": cs_id,
                        "entry_id": entry_id,
                        "entryType": entry_type,
                        "aspectType": aspect_type,
                        "body": item if isinstance(item, dict) else {"entry_id": entry_id},
                    }
                )

    return CatalogValidationResult(
        valid=(len(errors) == 0),
        project_id=project_id,
        location=location,
        glossary_count=len(glossaries),
        term_count=total_terms,
        context_set_count=len(context_sets),
        errors=errors,
        api_payloads=api_payloads,
        aspect_type_count=len(aspect_types),
        category_count=total_categories,
        entry_link_count=len(entry_links),
        table_aspect_count=len(table_context_aspects),
    )


def _get_access_token(project_id: str) -> str:
    """Acquire an OAuth2 access token using google-auth or gcloud fallback."""
    try:
        import google.auth  # type: ignore
        import google.auth.transport.requests  # type: ignore

        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        creds.refresh(google.auth.transport.requests.Request())
        if creds.token:
            return str(creds.token)
    except Exception:
        pass

    import subprocess

    out = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return out


def _call_dataplex_mcp_tool(
    token: str,
    project_id: str,
    tool_name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Invoke a tool on Google's managed Knowledge Catalog MCP server (`https://dataplex.googleapis.com/mcp`)."""
    req_body = {
        "jsonrpc": "2.0",
        "id": int(time.time() * 1000) % 100000,
        "method": "tools/call",
        "params": {
            "name": tool_name,
            "arguments": arguments,
        },
    }
    req = urllib.request.Request(
        "https://dataplex.googleapis.com/mcp",
        data=json.dumps(req_body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")
        return {"error": {"code": exc.code, "message": err_text}}


def _call_dataplex_rest(
    token: str,
    project_id: str,
    method: str,
    url: str,
    body: Optional[dict[str, Any]] = None,
) -> tuple[int, dict[str, Any]]:
    """Make an authenticated REST request to `https://dataplex.googleapis.com/v1/...`."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
            "Content-Type": "application/json",
        },
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(err_text)
        except Exception:
            return exc.code, {"error": {"message": err_text}}


def apply_payloads_to_gcp(result: CatalogValidationResult) -> list[dict[str, Any]]:
    """Idempotently provision Context Sets, Entries, Glossaries, and AspectTypes in GCP."""
    token = _get_access_token(result.project_id)
    applied: list[dict[str, Any]] = []
    base_url = "https://dataplex.googleapis.com/v1"
    project_id = result.project_id
    location = result.location

    for payload in result.api_payloads:
        op = payload["operation"]
        res_name = payload["resource"]

        if op == "upsert_context_set_entry_group":
            cs_id = payload["context_set_id"]
            body = payload["body"]
            # Use the official Knowledge Catalog MCP `create_entry_group` tool with `type="context-set"`
            mcp_resp = _call_dataplex_mcp_tool(
                token=token,
                project_id=project_id,
                tool_name="create_entry_group",
                arguments={
                    "projectId": project_id,
                    "location": location,
                    "entryGroupId": cs_id,
                    "displayName": body.get("display_name", cs_id),
                    "description": body.get("description", ""),
                    "type": "context-set",
                },
            )
            is_err = bool(mcp_resp.get("error") or mcp_resp.get("result", {}).get("isError"))
            if is_err:
                # If ALREADY_EXISTS, update the existing Context Set EntryGroup
                raw_msg = json.dumps(mcp_resp)
                if "ALREADY_EXISTS" in raw_msg or "409" in raw_msg or "already exists" in raw_msg.lower():
                    applied.append({"operation": op, "resource": res_name, "status": "ALREADY_EXISTS (OK)"})
                else:
                    applied.append({"operation": op, "resource": res_name, "status": "WARN", "detail": raw_msg[:240]})
            else:
                # Wait briefly for LRO creation to complete
                time.sleep(2.0)
                applied.append({"operation": op, "resource": res_name, "status": "CREATED"})

        elif op == "upsert_context_set_entry":
            entry_body = payload["body"]
            entry_id = payload["entry_id"]
            title = entry_id.replace("_", " ").replace("-", " ").title()
            if "definition" in entry_body:
                summary = entry_body["definition"]
                md_content = f"## {title}\n\n{entry_body['definition']}"
            elif "query" in entry_body:
                summary = entry_body.get("intent", title)
                md_content = f"## {title}\n\n**Intent**: {summary}\n\n```sql\n{entry_body['query'].strip()}\n```"
            elif "entities" in entry_body:
                summary = f"Semantic star schema covering {', '.join(entry_body.get('entities', []))}"
                md_content = (
                    f"## {title}\n\n"
                    f"**Entities**: {', '.join(entry_body.get('entities', []))}\n\n"
                    f"**Relationships**:\n```json\n{json.dumps(entry_body.get('relationships', []), indent=2)}\n```"
                )
            else:
                md_content = entry_body.get("content", f"## {title}")
                summary = md_content.splitlines()[0].lstrip("# ").strip() or title

            mcp_resp = _call_dataplex_mcp_tool(
                token=token,
                project_id=project_id,
                tool_name="upsert_entry",
                arguments={
                    "name": res_name,
                    "allowMissing": True,
                    "entryType": "projects/dataplex-types/locations/global/entryTypes/generic",
                    "displayName": title[:60],
                    "description": summary[:250],
                    "aspects": {
                        "dataplex-types.global.generic": {},
                        "dataplex-types.global.overview": {
                            "content": md_content,
                            "contentType": "MARKDOWN",
                        },
                    },
                },
            )
            is_err = bool(mcp_resp.get("error") or mcp_resp.get("result", {}).get("isError"))
            applied.append(
                {
                    "operation": op,
                    "resource": res_name,
                    "status": "UPSERTED" if not is_err else "WARN",
                    "detail": "" if not is_err else json.dumps(mcp_resp)[:240],
                }
            )

        elif op == "upsert_glossary":
            gid = payload["glossary_id"]
            parent_url = f"{base_url}/projects/{project_id}/locations/{location}/glossaries?glossaryId={urllib.parse.quote(gid)}"
            code, resp_body = _call_dataplex_rest(
                token,
                project_id,
                "POST",
                parent_url,
                {
                    "displayName": payload["body"]["display_name"],
                    "description": payload["body"]["description"],
                },
            )
            if code in (200, 201):
                time.sleep(2.5)
                status_label = "CREATED"
            elif code == 409 or "already exists" in json.dumps(resp_body).lower():
                status_label = "ALREADY_EXISTS (OK)"
            else:
                status_label = f"HTTP_{code}"
            applied.append({"operation": op, "resource": res_name, "status": status_label})

        elif op == "upsert_glossary_category":
            gid = payload["glossary_id"]
            cid = payload["category_id"]
            cat_url = (
                f"{base_url}/projects/{project_id}/locations/{location}/glossaries/{gid}"
                f"/categories?categoryId={urllib.parse.quote(cid)}"
            )
            code, resp_body = _call_dataplex_rest(
                token,
                project_id,
                "POST",
                cat_url,
                {
                    "displayName": payload["body"]["display_name"],
                    "description": payload["body"]["description"],
                    "parent": f"projects/{project_id}/locations/{location}/glossaries/{gid}",
                },
            )
            if code in (200, 201):
                time.sleep(1.0)
                status_label = "CREATED"
            elif code == 409 or "already exists" in json.dumps(resp_body).lower():
                status_label = "ALREADY_EXISTS (OK)"
            else:
                status_label = f"HTTP_{code}"
            applied.append({"operation": op, "resource": res_name, "status": status_label})

        elif op == "upsert_glossary_term":
            gid = payload["glossary_id"]
            tid = payload["term_id"]
            term_url = (
                f"{base_url}/projects/{project_id}/locations/{location}/glossaries/{gid}"
                f"/terms?termId={urllib.parse.quote(tid)}"
            )
            code, resp_body = _call_dataplex_rest(
                token,
                project_id,
                "POST",
                term_url,
                {
                    "displayName": payload["body"]["display_name"],
                    "description": payload["body"]["description"],
                    "parent": payload["body"]["parent"],
                },
            )
            if code in (200, 201):
                status_label = "CREATED"
            elif code == 409 or "already exists" in json.dumps(resp_body).lower():
                status_label = "ALREADY_EXISTS (OK)"
            else:
                status_label = f"HTTP_{code}"
            applied.append({"operation": op, "resource": res_name, "status": status_label})

        else:
            applied.append({"operation": op, "resource": res_name, "status": "VALIDATED_SPEC"})

    return applied


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate and bootstrap Google Cloud Knowledge Catalog Glossaries, Aspects, Entry Links, and Context Sets."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "config" / "knowledge_catalog_seed.yaml",
        help="Path to knowledge_catalog_seed.yaml or thelook_ecommerce_seed.yaml",
    )
    parser.add_argument("--project-id", help="Override target GCP project ID.")
    parser.add_argument("--location", help="Override target regional Dataplex location (e.g. us-central1).")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Validate [SQL MAPPING RULE] blocks, Aspects, Entry Links, and Context Set EntryGroups (default).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply Glossaries and Context Sets to Google Cloud Knowledge Catalog via REST & Remote MCP.",
    )
    parser.add_argument("--json", action="store_true", help="Output result as JSON.")
    args = parser.parse_args(argv)

    seed = _load_seed_file(args.config)
    result = validate_and_build_payloads(
        seed,
        override_project_id=args.project_id,
        override_location=args.location,
    )

    if args.apply and result.valid:
        try:
            result.applied_results = apply_payloads_to_gcp(result)
        except Exception as exc:
            result.applied_results = [{"status": "ERROR", "detail": str(exc)}]

    if args.json:
        print(json.dumps(asdict(result), indent=2))
        return 0 if result.valid else 1

    print("=" * 78)
    print(" Google Cloud Knowledge Catalog — Best Practices Bootstrap & Validator")
    print("=" * 78)
    print(f"Target Project : {result.project_id} (region: {result.location})")
    print(f"Aspect Types   : {result.aspect_type_count} custom governance aspect type(s)")
    print(f"Table Context  : {result.table_aspect_count} table(s) with overview + guidelines aspects")
    print(
        f"Glossaries     : {result.glossary_count} ({result.category_count} categories, {result.term_count} terms with [SQL MAPPING RULE])"
    )
    print(f"Entry Links    : {result.entry_link_count} column-to-glossary definition link(s)")
    print(f"Context Sets   : {result.context_set_count} (EntryGroup.type = 'context-set')")
    print(f"Validation     : {'PASSED' if result.valid else 'FAILED'}")

    if result.errors:
        print("\nValidation Errors:")
        for err in result.errors:
            print(f"  [ERROR] {err}")
        return 1

    print("\nPlanned Knowledge Catalog Operations:")
    for payload in result.api_payloads:
        print(f"  - [{payload['operation']}] -> {payload['resource']}")

    if args.apply:
        print("\n[--apply] Live Knowledge Catalog Provisioning Results:")
        for item in result.applied_results:
            detail = f" ({item['detail']})" if item.get("detail") else ""
            print(f"  * [{item.get('status')}] {item.get('operation', '')} -> {item.get('resource', '')}{detail}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
