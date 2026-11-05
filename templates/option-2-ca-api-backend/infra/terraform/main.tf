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

# 1. Enable Required Google Cloud APIs (including Managed CA AgentOps GA observability APIs)
locals {
  required_apis = [
    "geminidataanalytics.googleapis.com",
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "bigquery.googleapis.com",
    "aiplatform.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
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

# 2. Dedicated Least-Privilege Service Account for Cloud Run Backend
resource "google_service_account" "ca_backend_sa" {
  account_id   = "ca-api-option2-sa"
  display_name = "Conversational Analytics Option 2 Backend SA"
  depends_on   = [google_project_service.apis]
}

locals {
  sa_roles = [
    "roles/geminidataanalytics.dataAgentAdmin",
    "roles/geminidataanalytics.dataAgentStatelessUser",
    "roles/dataplex.catalogViewer",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataViewer",
    "roles/aiplatform.user",
    "roles/secretmanager.secretAccessor",
    "roles/logging.logWriter",
    "roles/cloudtrace.agent",
  ]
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

resource "google_project_iam_member" "sa_bindings" {
  for_each = toset(local.sa_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.ca_backend_sa.email}"
}

resource "google_project_iam_member" "agentops_monitoring_viewers" {
  for_each   = local.agentops_viewer_bindings
  project    = var.project_id
  role       = each.value.role
  member     = each.value.member
  depends_on = [google_project_service.apis]
}

# 3. Secret Manager Secrets for Looker Credentials
resource "google_secret_manager_secret" "looker_client_id" {
  secret_id = "looker-client-id"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret" "looker_client_secret" {
  secret_id = "looker-client-secret"
  replication {
    auto {}
  }
  depends_on = [google_project_service.apis]
}

# 4. BigQuery Audit Dataset (`conversation_logs`) for Telemetry & LookML Gap Detection
resource "google_bigquery_dataset" "conversation_logs" {
  dataset_id  = "conversation_logs"
  location    = var.bq_dataset_location
  description = "Audit telemetry and LookML gap logs for Conversational Analytics"
  depends_on  = [google_project_service.apis]
}

# 5. Cloud Run v2 Service with SSE Streaming & Warm Instance Settings
resource "google_cloud_run_v2_service" "ca_backend" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account                  = google_service_account.ca_backend_sa.email
    timeout                          = "300s"
    max_instance_request_concurrency = 40

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    containers {
      image = var.container_image

      resources {
        cpu_idle = false # Always allocate CPU for SSE streaming and async BQ logging
        limits = {
          cpu    = "2"
          memory = "2Gi"
        }
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "ENABLE_STRUCTURED_JSON_LOGS"
        value = "true"
      }
    }
  }

  depends_on = [google_project_iam_member.sa_bindings]
}
