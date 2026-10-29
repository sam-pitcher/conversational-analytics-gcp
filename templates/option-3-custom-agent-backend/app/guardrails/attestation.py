"""Deterministic Guardrails & OKF Attested Computation Verifier.

Implements the 3-layer guardrail architecture from
`option_3_custom_agent/deterministic_guardrails_and_attestation.md`:
1. Layer 1 — Read-Only SQL AST Verification (`verify_sql_is_readonly`):
   Uses `sqlglot` AST inspection (plus regex keyword defense-in-depth) to guarantee
   only `SELECT` / `WITH` queries execute and no DDL/DML statements can run.
2. Layer 2 — BigQuery Dry-Run Cost Gate (`dry_run_validate_bytes`):
   Executes a zero-cost BigQuery `--dry_run` job and blocks queries whose estimated
   scan exceeds `BQ_MAX_BYTES_BILLED`.
3. Layer 3 — OKF Attested Computation Loader & Attester (`load_attested_computations`,
   `attest_sql_equivalence`):
   Loads `type: Attested Computation` concepts from the OKF bundle so regulated KPIs
   use human-verified SQL/Looker definitions rather than unverified LLM SQL.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any
import yaml

try:
    import sqlglot
    from sqlglot import exp
except ImportError:  # pragma: no cover
    sqlglot = None  # type: ignore[assignment]
    exp = None  # type: ignore[assignment]

from app.config import Settings, settings

FORBIDDEN_SQL_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "TRUNCATE",
    "CREATE",
    "MERGE",
    "GRANT",
    "REVOKE",
    "CALL",
    "EXECUTE",
}


class SqlGuardrailViolationError(ValueError):
    """Raised when a candidate SQL query fails deterministic safety or cost guardrails."""


def verify_sql_is_readonly(sql: str) -> str:
    """Verify via sqlglot AST and token inspection that `sql` is a single read-only SELECT query."""
    if not sql or not sql.strip():
        raise SqlGuardrailViolationError("SQL query cannot be empty.")

    # Token defense-in-depth check
    cleaned = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
    upper_tokens = set(re.findall(r"\b[A-Z_]+\b", cleaned.upper()))
    forbidden_found = upper_tokens.intersection(FORBIDDEN_SQL_KEYWORDS)
    if forbidden_found:
        raise SqlGuardrailViolationError(
            f"Mutating or administrative SQL keywords are prohibited: {sorted(forbidden_found)}"
        )

    if sqlglot is not None and exp is not None:
        try:
            statements = sqlglot.parse(sql, read="bigquery")
        except Exception as exc:
            raise SqlGuardrailViolationError(f"Failed to parse BigQuery SQL AST: {exc}") from exc

        if len(statements) != 1 or statements[0] is None:
            raise SqlGuardrailViolationError(
                f"Exactly 1 SQL statement is permitted per execution (got {len(statements)})."
            )

        stmt = statements[0]
        if not isinstance(stmt, (exp.Select, exp.Union)):
            raise SqlGuardrailViolationError(
                f"Only SELECT / UNION read-only queries are permitted (got AST node {type(stmt).__name__})."
            )

        return stmt.sql(dialect="bigquery")

    # Fallback when sqlglot is not installed: enforce single SELECT/WITH statement
    non_empty_stmts = [s.strip() for s in cleaned.strip().rstrip(";").split(";") if s.strip()]
    if len(non_empty_stmts) != 1:
        raise SqlGuardrailViolationError(
            f"Exactly 1 SQL statement is permitted per execution (got {len(non_empty_stmts)})."
        )
    normalized = re.sub(r"\s+", " ", non_empty_stmts[0]).strip()
    if not normalized.upper().startswith(("SELECT ", "WITH ")):
        raise SqlGuardrailViolationError("Only SELECT / WITH read-only queries are permitted.")
    return normalized


def dry_run_validate_bytes(
    sql: str,
    max_bytes_billed: int | None = None,
    cfg: Settings = settings,
) -> int:
    """Run a BigQuery dry-run job and raise `SqlGuardrailViolationError` if scan exceeds limit."""
    verify_sql_is_readonly(sql)
    from google.cloud import bigquery

    limit = max_bytes_billed or cfg.bq_max_bytes_billed
    client = bigquery.Client(project=cfg.gcp_project_id)
    job_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    query_job = client.query(sql, job_config=job_config)
    estimated_bytes = int(query_job.total_bytes_processed or 0)

    if estimated_bytes > limit:
        raise SqlGuardrailViolationError(
            f"Query dry-run estimated {estimated_bytes:,} bytes, exceeding cap of {limit:,} bytes."
        )
    return estimated_bytes


def attest_sql_equivalence(golden_sql: str, candidate_sql: str) -> bool:
    """Return True if `candidate_sql` is read-only and AST-equivalent to `golden_sql`."""
    try:
        norm_golden = verify_sql_is_readonly(golden_sql)
        norm_candidate = verify_sql_is_readonly(candidate_sql)
        if sqlglot is None:
            return norm_golden.upper() == norm_candidate.upper()
        return norm_golden == norm_candidate
    except SqlGuardrailViolationError:
        return False


def load_attested_computations(
    bundle_dir: str | Path | None = None,
    cfg: Settings = settings,
) -> dict[str, dict[str, Any]]:
    """Scan the OKF v0.2 bundle for `type: Attested Computation` concepts and extract their `# Computation` block."""
    root = Path(bundle_dir or cfg.okf_bundle_path).resolve()
    computations: dict[str, dict[str, Any]] = {}
    if not root.exists():
        return computations

    for md_path in root.rglob("*.md"):
        text = md_path.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        parts = text.split("---\n", 2)
        if len(parts) < 3:
            continue
        frontmatter = yaml.safe_load(parts[1]) or {}
        if frontmatter.get("type") != "Attested Computation":
            continue

        body = parts[2]
        code_match = re.search(
            r"#\s+Computation\s+```(?:sql|json)?\n(.*?)```",
            body,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if not code_match:
            continue

        concept_id = md_path.stem
        computations[concept_id] = {
            "id": concept_id,
            "title": frontmatter.get("title", concept_id),
            "description": frontmatter.get("description", ""),
            "runtime": frontmatter.get("runtime", "bigquery"),
            "computation": code_match.group(1).strip(),
            "verified_by": (frontmatter.get("verified") or {}).get("by", "unknown"),
            "path": str(md_path),
        }

    return computations
