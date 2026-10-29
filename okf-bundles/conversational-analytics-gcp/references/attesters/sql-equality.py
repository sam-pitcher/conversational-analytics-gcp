#!/usr/bin/env python3
"""Deterministic SQL attester for OKF Attested Computations.

Normalizes candidate SQL and golden OKF SQL into canonical AST form (or token
sequence fallback when sqlglot is not installed) and verifies read-only safety
and structural equivalence.
"""

from __future__ import annotations

import re
import sys

FORBIDDEN_KEYWORDS = {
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
}


def normalize_sql(sql: str) -> str:
    """Normalize SQL string for deterministic comparison."""
    try:
        import sqlglot
        from sqlglot import optimizer

        parsed = sqlglot.parse_one(sql, read="bigquery")
        return optimizer.optimize(parsed).sql(dialect="bigquery")
    except Exception:
        # Fallback token normalization
        cleaned = re.sub(r"--.*?$", "", sql, flags=re.MULTILINE)
        cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
        cleaned = re.sub(r"\s+", " ", cleaned).strip().rstrip(";")
        return cleaned.upper()


def is_read_only(sql: str) -> bool:
    """Verify the SQL statement contains no mutating DDL/DML tokens."""
    tokens = set(re.findall(r"\b[A-Z_]+\b", sql.upper()))
    return tokens.isdisjoint(FORBIDDEN_KEYWORDS)


def attest(golden_sql: str, candidate_sql: str) -> bool:
    """Return True if candidate_sql is read-only and matches golden_sql."""
    if not is_read_only(candidate_sql):
        return False
    return normalize_sql(golden_sql) == normalize_sql(candidate_sql)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: sql-equality.py '<golden_sql>' '<candidate_sql>'", file=sys.stderr)
        sys.exit(2)
    matched = attest(sys.argv[1], sys.argv[2])
    sys.exit(0 if matched else 1)
