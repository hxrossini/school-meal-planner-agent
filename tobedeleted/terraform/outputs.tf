output "service_url" {
  description = "URL of the deployed Cloud Run agent service."
  value       = google_cloud_run_v2_service.agent_service.uri
}

output "service_account_email" {
  description = "Runtime service account email for the agent."
  value       = google_service_account.agent_sa.email
}

output "secret_name" {
  description = "Full resource name of the Secret Manager secret."
  value       = google_secret_manager_secret.agent_secret.name
}
