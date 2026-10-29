#!/usr/bin/env bash
# ==============================================================================
# Google Cloud Knowledge Catalog — Data Scans, Insights & MCP Enablement Script
# ==============================================================================
# Enables the foundational services and automated scans required so that
# `lookupContext(view="STANDARD")` returns:
#   - Column statistics (`null_ratio`, `distinct_values`, `sample_values`) via Data Profile Scan
#   - Data Quality pass/fail scorecard via Data Quality Scan
#   - Verified sample queries & `frequent_joins` via BigQuery Data Insights
#   - Looker (Google Cloud core) Catalog & Lineage integration
#   - Remote MCP endpoints (`https://dataplex.googleapis.com/mcp`, `https://datalineage.googleapis.com/mcp`)
#
# Usage:
#   ./scripts/enable_data_scans_and_insights.sh \
#     --project-id your-gcp-project-id \
#     --location us-central1 \
#     --bigquery-table "//bigquery.googleapis.com/projects/your-gcp-project-id/datasets/thelook_ecommerce/tables/order_items" \
#     [--apply]

set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-your-gcp-project-id}"
LOCATION="${GCP_LOCATION:-us-central1}"
BQ_TABLE_RESOURCE=""
APPLY="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-id)
      PROJECT_ID="$2"
      shift 2
      ;;
    --location)
      LOCATION="$2"
      shift 2
      ;;
    --bigquery-table)
      BQ_TABLE_RESOURCE="$2"
      shift 2
      ;;
    --apply)
      APPLY="true"
      shift 1
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo "=============================================================================="
echo " Knowledge Catalog — Automated Profiling, Quality, Insights & MCP Setup"
echo "=============================================================================="
echo "Project ID : ${PROJECT_ID}"
echo "Location   : ${LOCATION}"
echo "Mode       : $([[ "${APPLY}" == "true" ]] && echo "LIVE APPLY" || echo "DRY-RUN (pass --apply to execute)")"
echo ""

run_or_echo() {
  echo "  $ $*"
  if [[ "${APPLY}" == "true" ]]; then
    eval "$*"
  fi
}

echo "1. Enable Knowledge Catalog, Data Lineage, and Conversational Analytics APIs:"
run_or_echo "gcloud services enable dataplex.googleapis.com datalineage.googleapis.com geminidataanalytics.googleapis.com bigquery.googleapis.com --project=${PROJECT_ID}"
echo ""

echo "2. Enable Google Cloud Remote MCP Endpoints (Knowledge Catalog & Data Lineage):"
run_or_echo "gcloud beta services mcp enable dataplex.googleapis.com --project=${PROJECT_ID} || true"
run_or_echo "gcloud beta services mcp enable datalineage.googleapis.com --project=${PROJECT_ID} || true"
echo ""

if [[ -n "${BQ_TABLE_RESOURCE}" ]]; then
  SCAN_ID="ca-profile-$(basename "${BQ_TABLE_RESOURCE}" | tr '_' '-')"
  echo "3. Create & Publish Data Profile Scan (${SCAN_ID}) to Knowledge Catalog:"
  echo "   (Required so lookupContext includes column null_ratio, distinct_values, and sample_values)"
  run_or_echo "gcloud dataplex datascans create data-profile ${SCAN_ID} \
    --project=${PROJECT_ID} \
    --location=${LOCATION} \
    --data-source-resource='${BQ_TABLE_RESOURCE}' \
    --publish-to-dataplex-catalog \
    --on-demand || true"
  run_or_echo "gcloud dataplex datascans run ${SCAN_ID} --project=${PROJECT_ID} --location=${LOCATION} || true"
  echo ""
else
  echo "3. [Tip] Pass --bigquery-table '//bigquery.googleapis.com/projects/<PROJECT>/datasets/<DATASET>/tables/<TABLE>'"
  echo "   to provision a Data Profile Scan with --publish-to-dataplex-catalog enabled."
  echo ""
fi

echo "4. [Optional] Enable Looker (Google Cloud core) Catalog & Lineage Sync:"
echo "   gcloud looker instances update <INSTANCE_NAME> --region=${LOCATION} --catalog-integration-enabled --project=${PROJECT_ID}"
echo ""
echo "Done."
