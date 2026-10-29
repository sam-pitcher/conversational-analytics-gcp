variable "project_id" {
  description = "Project #3: Platform / Agent Runtime Google Cloud Project ID"
  type        = string
}

variable "data_project_id" {
  description = "Project #1: Data & Semantic Layer Google Cloud Project ID (defaults to project_id if single-project)"
  type        = string
  default     = ""
}

variable "bq_execution_project_id" {
  description = "Project #2: BigQuery Slot Execution & FinOps Billing Project ID (defaults to project_id if single-project)"
  type        = string
  default     = ""
}

variable "bq_auth_mode" {
  description = "Pluggable BigQuery & CA API authentication mode: USER_DELEGATION or SERVICE_ACCOUNT"
  type        = string
  default     = "USER_DELEGATION"
}

variable "authorized_human_users" {
  description = "List of IAM principals (e.g. ['user:analyst@example.com', 'group:bi-team@example.com']) granted roles/run.invoker"
  type        = list(string)
  default     = []
}

variable "region" {
  description = "Primary Cloud Run & Vertex AI Agent Engine deployment region"
  type        = string
  default     = "us-central1"
}

variable "bq_dataset_location" {
  description = "BigQuery location for the adk_logs and conversation_logs telemetry datasets"
  type        = string
  default     = "US"
}

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "ca-custom-agent-option3"
}

variable "container_image" {
  description = "Container image URI in Artifact Registry"
  type        = string
  default     = "us-central1-docker.pkg.dev/your-gcp-project-id/ca-agents/ca-custom-agent-option3:latest"
}
