variable "project_id" {
  type        = string
  description = "Target Google Cloud Project ID for OOTB Conversational Analytics & Knowledge Catalog."
}

variable "region" {
  type        = string
  default     = "us-central1"
  description = "Default Google Cloud region."
}

variable "bq_dataset_location" {
  type        = string
  default     = "US"
  description = "BigQuery multi-region or region for the conversation_logs FinOps dataset."
}

variable "data_steward_principals" {
  type        = list(string)
  default     = []
  description = "IAM principals (e.g. ['group:data-stewards@example.com']) granted dataAgentCreator & catalogEditor."
}

variable "business_consumer_principals" {
  type        = list(string)
  default     = []
  description = "IAM principals (e.g. ['group:analytics-consumers@example.com']) granted dataAgentUser & catalogViewer."
}
