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

locals {
  effective_data_project      = var.data_project_id != "" ? var.data_project_id : var.project_id
  effective_execution_project = var.bq_execution_project_id != "" ? var.bq_execution_project_id : var.project_id

  required_apis = [
    "dataplex.googleapis.com",
    "datalineage.googleapis.com",
    "bigquery.googleapis.com",
    "aiplatform.googleapis.com",
    "firestore.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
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

# 2. Dedicated Least-Privilege Service Account (`ca-agent-runtime` - TDD §9.3)
resource "google_service_account" "ca_agent_sa" {
  account_id   = "ca-custom-agent-option3-sa"
  display_name = "Conversational Analytics Option 3 Custom Agent SA"
  depends_on   = [google_project_service.apis]
}

locals {
  platform_sa_roles = [
    "roles/aiplatform.user",
    "roles/datastore.user",
    "roles/secretmanager.secretAccessor",
    "roles/logging.logWriter",
    "roles/cloudtrace.agent",
    "roles/bigquery.dataEditor",
  ]
}

resource "google_project_iam_member" "sa_bindings" {
  for_each = toset(local.platform_sa_roles)
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.ca_agent_sa.email}"
}

# Cross-Project IAM: Project #1 (Data & Semantic Layer Project)
resource "google_project_iam_member" "data_project_catalog_viewer" {
  project = local.effective_data_project
  role    = "roles/dataplex.catalogViewer"
  member  = "serviceAccount:${google_service_account.ca_agent_sa.email}"
}

resource "google_project_iam_member" "data_project_mcp_tool_user" {
  project = local.effective_data_project
  role    = "roles/mcp.toolUser"
  member  = "serviceAccount:${google_service_account.ca_agent_sa.email}"
}

resource "google_project_iam_member" "data_project_bq_viewer" {
  count   = var.bq_auth_mode == "SERVICE_ACCOUNT" ? 1 : 0
  project = local.effective_data_project
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.ca_agent_sa.email}"
}

# Cross-Project IAM: Project #2 (BigQuery Execution Project)
resource "google_project_iam_member" "execution_project_job_user" {
  project = local.effective_execution_project
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.ca_agent_sa.email}"
}

# 3. Two-Tier Firestore Native Database & 768-Dim KNN Vector Index (TDD §7.5)
resource "google_firestore_database" "session_db" {
  project     = var.project_id
  name        = "conversational-analytics-platform"
  location_id = var.region
  type        = "FIRESTORE_NATIVE"
  depends_on  = [google_project_service.apis]
}

resource "google_firestore_index" "memories_vector_index" {
  project    = var.project_id
  database   = google_firestore_database.session_db.name
  collection = "memories"

  fields {
    field_path = "__name__"
    order      = "ASCENDING"
  }

  fields {
    field_path = "vector_embedding"
    vector_config {
      dimension = 768
      flat {}
    }
  }
}

# 4. BigQuery AgentOps Datasets (`conversation_logs` & `adk_logs` - TDD §8.3.4)
resource "google_bigquery_dataset" "conversation_logs" {
  dataset_id  = "conversation_logs"
  location    = var.bq_dataset_location
  description = "Audit telemetry and LookML gap logs for Custom Conversational Analytics Agent"
  depends_on  = [google_project_service.apis]
}

resource "google_bigquery_dataset" "adk_logs" {
  dataset_id  = "adk_logs"
  location    = var.bq_dataset_location
  description = "AgentOps production telemetry and evaluation run datasets (TDD Chapter 8)"
  depends_on  = [google_project_service.apis]
}

resource "google_bigquery_table" "production_logs" {
  dataset_id          = google_bigquery_dataset.adk_logs.dataset_id
  table_id            = "conversational_analytics_production_logs"
  deletion_protection = false

  time_partitioning {
    type  = "DAY"
    field = "timestamp"
  }

  clustering = ["agent", "event_type", "session_id"]

  schema = jsonencode([
    { name = "timestamp", type = "TIMESTAMP", mode = "REQUIRED" },
    { name = "event_type", type = "STRING", mode = "NULLABLE" },
    { name = "agent", type = "STRING", mode = "NULLABLE" },
    { name = "session_id", type = "STRING", mode = "NULLABLE" },
    { name = "invocation_id", type = "STRING", mode = "NULLABLE" },
    { name = "user_id", type = "STRING", mode = "NULLABLE" },
    { name = "content", type = "JSON", mode = "NULLABLE" },
    { name = "latency_ms", type = "JSON", mode = "NULLABLE" },
    { name = "status", type = "STRING", mode = "NULLABLE" },
    { name = "error_message", type = "STRING", mode = "NULLABLE" }
  ])
}

# 5. Cloud Run v2 Service with SSE Streaming & Warm Instance Settings
resource "google_cloud_run_v2_service" "ca_custom_agent" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account                  = google_service_account.ca_agent_sa.email
    timeout                          = "300s"
    max_instance_request_concurrency = 40

    scaling {
      min_instance_count = 1
      max_instance_count = 20
    }

    containers {
      image = var.container_image

      resources {
        cpu_idle = false
        limits = {
          cpu    = "2"
          memory = "4Gi"
        }
      }

      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
      env {
        name  = "BQ_DATA_PROJECT_ID"
        value = local.effective_data_project
      }
      env {
        name  = "BQ_EXECUTION_PROJECT_ID"
        value = local.effective_execution_project
      }
      env {
        name  = "BQ_AUTH_MODE"
        value = var.bq_auth_mode
      }
      env {
        name  = "ADK_STORAGE_MODE"
        value = "FIRESTORE"
      }
      env {
        name  = "FIRESTORE_DATABASE"
        value = google_firestore_database.session_db.name
      }
      env {
        name  = "GCP_LOCATION"
        value = var.region
      }
      env {
        name  = "ENABLE_STRUCTURED_JSON_LOGS"
        value = "true"
      }
      env {
        name  = "ENABLE_BQ_LOGS"
        value = "true"
      }
      env {
        name  = "KNOWLEDGE_CATALOG_CACHE_TTL_SECONDS"
        value = "300"
      }
    }
  }

  depends_on = [google_project_iam_member.sa_bindings]
}

# 6. Authorized Human Invokers (`roles/run.invoker` - TDD §9.4.1)
resource "google_cloud_run_v2_service_iam_member" "human_invokers" {
  for_each = toset(var.authorized_human_users)
  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.ca_custom_agent.name
  role     = "roles/run.invoker"
  member   = each.value
}

# 7. AgentOps Serverless Evaluation Cloud Run Job (`conversational-analytics-eval-job` - TDD §8.1.6)
resource "google_cloud_run_v2_job" "eval_job" {
  name     = "${var.service_name}-eval-job"
  location = var.region

  template {
    template {
      service_account = google_service_account.ca_agent_sa.email
      timeout         = "1800s"

      containers {
        image   = var.container_image
        command = ["python", "scripts/sync_evals_to_bigquery.py"]
        args    = ["--eval-file", "tests/eval/domain_easy_kpis.evalset.json", "--project-id", var.project_id]
      }
    }
  }

  depends_on = [google_bigquery_table.production_logs]
}
