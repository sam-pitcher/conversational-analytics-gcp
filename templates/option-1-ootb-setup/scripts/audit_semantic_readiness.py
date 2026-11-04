#!/usr/bin/env python3
"""Enterprise LookML & BigQuery Semantic Layer Readiness Auditor (0-100 Rubric).

Audits LookML (.view.lkml / .model.lkml) files and/or BigQuery table JSON schemas
against the 6-pillar Conversational Analytics Readiness Rubric before enabling
Option 1 (OOTB), Option 2 (CA API), or Option 3 (Custom ADK):

  1. Primary Key Integrity (20 pts): Views define `primary_key: yes`
  2. Business Descriptions (25 pts): Visible fields include business `description:`
  3. Synonym Enrichment (15 pts): Key fields include `synonyms:` (with Legacy LookML Runtime disabled)
  4. Partition Pruning Guardrails (20 pts): Explores enforce `always_filter`,
     `conditionally_filter`, or `sql_always_where`
  5. Aggregate Awareness (10 pts): Explores define `aggregate_table` rollups
  6. Technical Key Hygiene (10 pts): Raw `_id` / `_key` dimensions set `hidden: yes`
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

SAMPLE_LOOKML_CONTENT = """
connection: "enterprise_bigquery"

explore: order_items_curated {
  label: "Order Items & Net Revenue"
  description: "Curated commerce Explore for Net Recognized Revenue, AOV, and order fulfillment."
  fields: [ALL_FIELDS*, -order_items.internal_audit_hash]
  always_filter: {
    filters: [order_items.created_date: "90 days"]
  }
  aggregate_table: monthly_revenue_rollup {
    query: {
      dimensions: [order_items.created_month]
      measures: [order_items.net_recognized_revenue, order_items.average_order_value]
    }
    materialization: {
      datagroup_trigger: ecommerce_etl_datagroup
    }
  }
}

view: order_items {
  sql_table_name: `curated_analytics.fact_order_items` ;;

  dimension: order_item_id {
    primary_key: yes
    hidden: yes
    type: string
    description: "Unique primary key for each order line item."
    sql: ${TABLE}.order_item_id ;;
  }

  dimension: order_id {
    hidden: yes
    type: string
    description: "Foreign key to parent order header."
    sql: ${TABLE}.order_id ;;
  }

  dimension_group: created {
    type: time
    timeframes: [raw, date, week, month, quarter, year]
    description: "Order creation timestamp in UTC."
    synonyms: ["order date", "purchase date", "transaction date"]
    sql: ${TABLE}.created_at ;;
  }

  dimension: status {
    type: string
    description: "Fulfillment lifecycle status (Complete, Processing, Cancelled, Returned)."
    synonyms: ["order status", "fulfillment state"]
    sql: ${TABLE}.status ;;
  }

  measure: net_recognized_revenue {
    type: sum
    value_format_name: usd
    description: "Total net realized revenue after discounts, excluding Cancelled and Returned orders."
    synonyms: ["NRR", "net revenue", "net sales", "recognized revenue"]
    filters: [status: "-Cancelled,-Returned"]
    sql: ${TABLE}.sale_price - COALESCE(${TABLE}.discount_amount, 0) ;;
  }

  measure: average_order_value {
    type: number
    value_format_name: usd
    description: "Average net revenue per distinct completed order (AOV)."
    synonyms: ["AOV", "average basket size", "mean order value"]
    sql: SAFE_DIVIDE(${net_recognized_revenue}, COUNT(DISTINCT ${order_id})) ;;
  }
}
"""


@dataclass
class PillarScore:
    name: str
    score: int
    max_score: int
    status: str
    finding: str
    remediation: str


@dataclass
class ReadinessAuditReport:
    target: str
    total_score: int
    max_score: int
    grade: str
    passed: bool
    pillars: list[PillarScore]


def _extract_field_blocks(lookml_text: str) -> list[str]:
    """Extract top-level dimension, dimension_group, and measure blocks."""
    pattern = re.compile(
        r"\b(?:dimension|dimension_group|measure)\s*:\s*[a-zA-Z0-9_]+\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}",
        re.MULTILINE | re.DOTALL,
    )
    return [m.group(0) for m in pattern.finditer(lookml_text)]


def audit_lookml_text(lookml_text: str, target_name: str = "lookml_project", min_score: int = 80) -> ReadinessAuditReport:
    """Score LookML content against the 6-pillar 0-100 Conversational Analytics Readiness Rubric."""
    views_found = len(re.findall(r"\bview\s*:\s*[a-zA-Z0-9_]+\s*\{", lookml_text))
    pk_found = len(re.findall(r"\bprimary_key\s*:\s*yes\b", lookml_text))

    field_blocks = _extract_field_blocks(lookml_text)
    visible_blocks = [
        b for b in field_blocks if not re.search(r"\bhidden\s*:\s*yes\b", b)
    ]
    tech_key_blocks = [
        b
        for b in field_blocks
        if re.search(r"\bdimension\s*:\s*[a-zA-Z0-9_]*(?:_id|_key)\b", b)
    ]
    hidden_tech_keys = [
        b for b in tech_key_blocks if re.search(r"\bhidden\s*:\s*yes\b", b)
    ]

    described_visible = [
        b for b in visible_blocks if re.search(r'\bdescription\s*:\s*"[^"]{5,}"', b)
    ]
    synonym_visible = [
        b
        for b in visible_blocks
        if re.search(r'\bsynonyms\s*:\s*(?:\[[^\]]+\]|"[^"]+")', b)
    ]

    has_partition_filter = bool(
        re.search(
            r"\b(?:always_filter|conditionally_filter|sql_always_where)\b",
            lookml_text,
        )
    )
    has_aggregate_table = bool(re.search(r"\baggregate_table\s*:", lookml_text))

    pillars: list[PillarScore] = []

    # 1. Primary Key Integrity (20 pts)
    if views_found == 0 or pk_found >= views_found:
        pk_score = 20
        pk_status = "PASS"
        pk_finding = f"{pk_found}/{max(1, views_found)} views define `primary_key: yes`."
        pk_remediation = "None."
    elif pk_found > 0:
        pk_score = int(round(20 * (pk_found / views_found)))
        pk_status = "WARN"
        pk_finding = f"{pk_found}/{views_found} views define `primary_key: yes`."
        pk_remediation = "Add `primary_key: yes` to every LookML view to prevent symmetric aggregate fanouts."
    else:
        pk_score = 0
        pk_status = "FAIL"
        pk_finding = "No `primary_key: yes` declarations found."
        pk_remediation = "Declare `primary_key: yes` on the unique key dimension of every view."
    pillars.append(PillarScore("1. Primary Key Integrity", pk_score, 20, pk_status, pk_finding, pk_remediation))

    # 2. Business Descriptions (25 pts)
    total_vis = len(visible_blocks)
    desc_ratio = (len(described_visible) / total_vis) if total_vis > 0 else 0.0
    desc_score = min(25, int(round(25 * min(1.0, desc_ratio / 0.85))))
    desc_status = "PASS" if desc_score >= 22 else ("WARN" if desc_score >= 12 else "FAIL")
    pillars.append(
        PillarScore(
            "2. Business Field Descriptions",
            desc_score,
            25,
            desc_status,
            f"{len(described_visible)}/{total_vis} visible fields ({desc_ratio:.0%}) have business descriptions.",
            "Add clear `description:` attributes (with units & exclusions) to >=85% of visible fields."
            if desc_score < 22
            else "None.",
        )
    )

    # 3. Synonym & Acronym Enrichment (15 pts)
    syn_ratio = (len(synonym_visible) / total_vis) if total_vis > 0 else 0.0
    syn_score = min(15, int(round(15 * min(1.0, syn_ratio / 0.50))))
    syn_status = "PASS" if syn_score >= 12 else ("WARN" if syn_score >= 6 else "FAIL")
    pillars.append(
        PillarScore(
            "3. Field Synonyms (`synonyms:`)",
            syn_score,
            15,
            syn_status,
            f"{len(synonym_visible)}/{total_vis} visible fields ({syn_ratio:.0%}) define `synonyms:`.",
            "Add `synonyms: [\"acronym\", \"business_synonym\"]` to key dimensions and measures (requires 'Use Legacy LookML Runtime' disabled)."
            if syn_score < 12
            else "None.",
        )
    )

    # 4. Partition Pruning Guardrails (20 pts)
    part_score = 20 if has_partition_filter else 0
    pillars.append(
        PillarScore(
            "4. Partition Pruning Guardrails",
            part_score,
            20,
            "PASS" if has_partition_filter else "FAIL",
            "Explore enforces `always_filter`, `conditionally_filter`, or `sql_always_where`."
            if has_partition_filter
            else "No partition filter guardrail found on Explore.",
            "None."
            if has_partition_filter
            else "Add `always_filter` or `sql_always_where` on the BigQuery partition date column.",
        )
    )

    # 5. Aggregate Awareness (10 pts)
    agg_score = 10 if has_aggregate_table else 0
    pillars.append(
        PillarScore(
            "5. Aggregate Awareness Rollups",
            agg_score,
            10,
            "PASS" if has_aggregate_table else "WARN",
            "`aggregate_table` rollup defined on Explore."
            if has_aggregate_table
            else "No `aggregate_table` rollup found.",
            "None."
            if has_aggregate_table
            else "Define an `aggregate_table` for common monthly/daily KPI rollups to reduce slot cost and latency.",
        )
    )

    # 6. Technical Key Hygiene (10 pts)
    if not tech_key_blocks or len(hidden_tech_keys) == len(tech_key_blocks):
        key_score = 10
        key_status = "PASS"
        key_finding = f"{len(hidden_tech_keys)}/{len(tech_key_blocks)} technical `_id`/`_key` dimensions set `hidden: yes`."
        key_rem = "None."
    else:
        ratio = len(hidden_tech_keys) / len(tech_key_blocks)
        key_score = int(round(10 * ratio))
        key_status = "WARN"
        key_finding = f"{len(hidden_tech_keys)}/{len(tech_key_blocks)} technical `_id`/`_key` dimensions set `hidden: yes`."
        key_rem = "Set `hidden: yes` on raw surrogate and foreign key dimensions so agents do not group by raw IDs."
    pillars.append(PillarScore("6. Technical Key Hygiene", key_score, 10, key_status, key_finding, key_rem))

    total = sum(p.score for p in pillars)
    grade = "A (Production Ready)" if total >= 90 else ("B (Production Ready)" if total >= 80 else ("C (Needs Curation)" if total >= 65 else "D (Not Ready)"))
    return ReadinessAuditReport(
        target=target_name,
        total_score=total,
        max_score=100,
        grade=grade,
        passed=(total >= min_score),
        pillars=pillars,
    )


def format_audit_markdown(report: ReadinessAuditReport) -> str:
    rows = "\n".join(
        f"| **{p.name}** | `{p.score}/{p.max_score}` | **{p.status}** | {p.finding} | {p.remediation} |"
        for p in report.pillars
    )
    badge = "PASSED" if report.passed else "FAILED"
    return f"""# Conversational Analytics Semantic Readiness Audit Report

- **Target Audited:** `{report.target}`
- **Overall Score:** **{report.total_score} / {report.max_score}** (`{report.grade}`)
- **Production Gate Status:** **{badge}**

| Rubric Pillar | Score | Status | Finding | Actionable Remediation |
| :--- | :--- | :--- | :--- | :--- |
{rows}
"""


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit LookML files against the 0-100 Conversational Analytics Readiness Rubric."
    )
    parser.add_argument(
        "--lookml-dir",
        type=Path,
        help="Path to LookML directory containing .lkml files.",
    )
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Run audit against the built-in curated enterprise reference LookML.",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=80,
        help="Minimum passing score (default: 80).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output audit report as JSON.",
    )
    args = parser.parse_args(argv)

    if args.lookml_dir:
        if not args.lookml_dir.exists():
            raise SystemExit(f"LookML directory not found: {args.lookml_dir}")
        files = sorted(args.lookml_dir.rglob("*.lkml"))
        if not files:
            raise SystemExit(f"No .lkml files found under {args.lookml_dir}")
        combined = "\n".join(f.read_text(encoding="utf-8", errors="ignore") for f in files)
        target_label = str(args.lookml_dir)
    else:
        combined = SAMPLE_LOOKML_CONTENT
        target_label = "built-in-reference-lookml"

    report = audit_lookml_text(combined, target_name=target_label, min_score=args.min_score)

    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        print(format_audit_markdown(report))

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
