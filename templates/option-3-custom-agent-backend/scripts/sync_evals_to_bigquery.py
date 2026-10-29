"""AgentOps Evaluation Sync Script (`sync_evals_to_bigquery.py` - TDD §8.1.5).

Parses ADK evaluation run results (`.evalset.json` or evaluation output JSON) and
streams summary metrics into `adk_logs.dim_metric_runs` and item-level scores into
`adk_logs.dim_metric_items` in BigQuery.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import uuid


def build_bigquery_eval_rows(
    eval_payload: dict[str, Any],
    agent_name: str = "conversational_analytics_orchestrator",
    suite_name: str = "domain_easy_kpis",
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Transform an evaluation suite/result payload into (`dim_metric_runs` row, `dim_metric_items` rows)."""
    run_id = eval_payload.get("run_id") or f"eval_{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    cases = eval_payload.get("eval_cases", [])

    item_rows: list[dict[str, Any]] = []
    traj_scores: list[float] = []
    resp_scores: list[float] = []

    for idx, case in enumerate(cases):
        case_id = case.get("eval_id") or f"case_{idx + 1}"
        traj = float(case.get("tool_trajectory_avg_score", 1.0))
        resp = float(case.get("response_match_score", 1.0))
        traj_scores.append(traj)
        resp_scores.append(resp)
        item_rows.append(
            {
                "run_id": run_id,
                "case_id": case_id,
                "suite_name": suite_name,
                "agent_name": agent_name,
                "user_prompt": case.get("user_prompt", ""),
                "expected_tools": json.dumps(case.get("expected_tool_use", [])),
                "tool_trajectory_score": traj,
                "response_match_score": resp,
                "passed": traj >= 0.8 and resp >= 0.7,
                "created_at": now_iso,
            }
        )

    avg_traj = round(sum(traj_scores) / len(traj_scores), 4) if traj_scores else 0.0
    avg_resp = round(sum(resp_scores) / len(resp_scores), 4) if resp_scores else 0.0
    run_row = {
        "run_id": run_id,
        "suite_name": suite_name,
        "agent_name": agent_name,
        "total_cases": len(cases),
        "avg_tool_trajectory_score": avg_traj,
        "avg_response_match_score": avg_resp,
        "passed_cases": sum(1 for item in item_rows if item["passed"]),
        "created_at": now_iso,
    }
    return run_row, item_rows


def sync_eval_file_to_bigquery(
    eval_file: Path,
    project_id: str,
    dataset_id: str = "adk_logs",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Read an evaluation JSON file and insert rows into `dim_metric_runs` and `dim_metric_items`."""
    payload = json.loads(eval_file.read_text(encoding="utf-8"))
    run_row, item_rows = build_bigquery_eval_rows(
        eval_payload=payload,
        agent_name=payload.get("agent_name", "conversational_analytics_orchestrator"),
        suite_name=eval_file.stem,
    )
    if dry_run:
        return {"dry_run": True, "run": run_row, "items": item_rows}

    from google.cloud import bigquery  # type: ignore

    client = bigquery.Client(project=project_id)
    runs_table = f"{project_id}.{dataset_id}.dim_metric_runs"
    items_table = f"{project_id}.{dataset_id}.dim_metric_items"
    client.insert_rows_json(runs_table, [run_row])
    if item_rows:
        client.insert_rows_json(items_table, item_rows)
    return {"dry_run": False, "run": run_row, "items_inserted": len(item_rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync ADK Evaluation Runs to BigQuery adk_logs.")
    parser.add_argument("--eval-file", type=Path, required=True)
    parser.add_argument("--project-id", type=str, default="your-gcp-project-id")
    parser.add_argument("--dataset-id", type=str, default="adk_logs")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    res = sync_eval_file_to_bigquery(
        eval_file=args.eval_file,
        project_id=args.project_id,
        dataset_id=args.dataset_id,
        dry_run=args.dry_run,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
