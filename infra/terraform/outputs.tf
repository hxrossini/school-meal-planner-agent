output "service_account_email" {
  description = "Least-privilege runtime service account email."
  value       = google_service_account.agent_runtime.email
}

output "secret_id" {
  description = "Secret Manager resource ID for the Gemini API key."
  value       = google_secret_manager_secret.gemini_api_key.secret_id
}

output "artifact_registry_repo" {
  description = "Artifact Registry repository ID."
  value       = google_artifact_registry_repository.agent_images.repository_id
}
