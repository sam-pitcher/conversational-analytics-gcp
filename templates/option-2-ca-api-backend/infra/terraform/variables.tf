variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "region" {
  description = "Primary Cloud Run deployment region"
  type        = string
  default     = "us-central1"
}

variable "bq_dataset_location" {
  description = "BigQuery location for the conversation_logs telemetry dataset"
  type        = string
  default     = "US"
}

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "ca-api-option2-backend"
}

variable "container_image" {
  description = "Container image URI in Artifact Registry"
  type        = string
  default     = "us-central1-docker.pkg.dev/your-gcp-project-id/ca-agents/ca-api-option2-backend:latest"
}

variable "agentops_monitoring_viewer_principals" {
  description = "IAM principals (e.g. ['group:agentops-auditors@example.com']) granted the 5 read-only CA AgentOps (GA) Monitoring Dashboard roles"
  type        = list(string)
  default     = []
}
