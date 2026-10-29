output "enabled_apis" {
  description = "Google Cloud APIs enabled for OOTB Conversational Analytics."
  value       = [for s in google_project_service.apis : s.service]
}

output "finops_audit_view_fqn" {
  description = "BigQuery view FQN for auditing Conversational Analytics query cost and slot usage."
  value       = "${var.project_id}.${google_bigquery_dataset.conversation_logs.dataset_id}.${google_bigquery_table.v_bq_ca_cost_and_job_audit.table_id}"
}
