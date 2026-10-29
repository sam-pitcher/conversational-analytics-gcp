output "cloud_run_service_url" {
  description = "Deployed Cloud Run Service URL"
  value       = google_cloud_run_v2_service.custom_agent_backend.uri
}

output "service_account_email" {
  description = "Least-privilege Service Account email for the Option 3 Custom Agent Backend"
  value       = google_service_account.custom_agent_sa.email
}

output "bigquery_audit_dataset" {
  description = "BigQuery dataset ID for conversation_logs and lookml_gaps"
  value       = google_bigquery_dataset.conversation_logs.dataset_id
}
