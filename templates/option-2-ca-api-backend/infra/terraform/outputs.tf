output "cloud_run_service_url" {
  description = "Deployed Cloud Run Service URL"
  value       = google_cloud_run_v2_service.ca_backend.uri
}

output "service_account_email" {
  description = "Least-privilege Service Account email for the Option 2 Backend"
  value       = google_service_account.ca_backend_sa.email
}

output "bigquery_audit_dataset" {
  description = "BigQuery dataset ID for conversation_logs and lookml_gaps"
  value       = google_bigquery_dataset.conversation_logs.dataset_id
}
