terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.30.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Enable Required Google Cloud APIs for Option 1 (OOTB Conversational Analytics & CA AgentOps GA)
locals {
  required_apis = [
    "geminidataanalytics.googleapis.com",
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "bigquery.googleapis.com",
    "monitoring.googleapis.com",
    "cloudtrace.googleapis.com",
    "logging.googleapis.com",
  ]
}

resource "google_project_service" "apis" {
  for_each           = toset(local.required_apis)
  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# 2. Persona-Based Least-Privilege IAM Bindings (TDD Chapter 2)
# 2a. Data Stewards / Analytics Engineers (Author OOTB Data Agents, Glossaries & Context Sets)
resource "google_project_iam_member" "steward_agent_creator" {
  for_each   = toset(var.data_steward_principals)
  project    = var.project_id
  role       = "roles/geminidataanalytics.dataAgentCreator"
  member     = each.value
  depends_on = [google_project_service.apis]
}

resource "google_project_iam_member" "steward_catalog_editor" {
  for_each   = toset(var.data_steward_principals)
  project    = var.project_id
  role       = "roles/dataplex.catalogEditor"
  member     = each.value
  depends_on = [google_project_service.apis]
}

# 2b. Business Analysts / Self-Service OOTB Consumers
resource "google_project_iam_member" "consumer_agent_user" {
  for_each   = toset(var.business_consumer_principals)
  project    = var.project_id
  role       = "roles/geminidataanalytics.dataAgentUser"
  member     = each.value
  depends_on = [google_project_service.apis]
}

resource "google_project_iam_member" "consumer_catalog_viewer" {
  for_each   = toset(var.business_consumer_principals)
  project    = var.project_id
  role       = "roles/dataplex.catalogViewer"
  member     = each.value
  depends_on = [google_project_service.apis]
}

resource "google_project_iam_member" "consumer_bq_job_user" {
  for_each   = toset(var.business_consumer_principals)
  project    = var.project_id
  role       = "roles/bigquery.jobUser"
  member     = each.value
  depends_on = [google_project_service.apis]
}

# 2c. Agent Owners, Platform Engineers & FinOps Auditors (CA AgentOps GA Monitoring Dashboard Viewers)
locals {
  agentops_viewer_roles = [
    "roles/geminidataanalytics.viewer",
    "roles/monitoring.viewer",
    "roles/cloudtrace.user",
    "roles/logging.viewer",
    "roles/cloudaicompanion.user",
  ]
  agentops_viewer_bindings = {
    for pair in setproduct(var.agentops_monitoring_viewer_principals, local.agentops_viewer_roles) :
    "${pair[0]}::${pair[1]}" => {
      member = pair[0]
      role   = pair[1]
    }
  }
}

resource "google_project_iam_member" "agentops_monitoring_viewers" {
  for_each   = local.agentops_viewer_bindings
  project    = var.project_id
  role       = each.value.role
  member     = each.value.member
  depends_on = [google_project_service.apis]
}

# 3. FinOps & Telemetry Audit Dataset + View (TDD Chapter 7)
resource "google_bigquery_dataset" "conversation_logs" {
  dataset_id  = "conversation_logs"
  location    = var.bq_dataset_location
  description = "FinOps cost, slot, and query telemetry audit views for OOTB Conversational Analytics"
  depends_on  = [google_project_service.apis]
}

resource "google_bigquery_table" "v_bq_ca_cost_and_job_audit" {
  dataset_id          = google_bigquery_dataset.conversation_logs.dataset_id
  table_id            = "v_bq_ca_cost_and_job_audit"
  deletion_protection = false

  view {
    use_legacy_sql = false
    query          = <<-EOT
      SELECT
        DATE(creation_time) AS query_date,
        user_email,
        job_id,
        total_bytes_billed,
        ROUND(total_bytes_billed / POW(1024, 4) * 6.25, 4) AS estimated_on_demand_cost_usd,
        total_slot_ms,
        TIMESTAMP_DIFF(end_time, start_time, MILLISECOND) AS execution_latency_ms,
        cache_hit,
        statement_type,
        query
      FROM `region-${lower(var.bq_dataset_location)}.INFORMATION_SCHEMA.JOBS_BY_PROJECT`
      WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
        AND job_type = 'QUERY'
        AND state = 'DONE'
    EOT
  }
}
