variable "project_id" {
  description = "GCP Project ID where the agent resources will be provisioned."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud Run and Vertex AI."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Name of the Cloud Run agent service."
  type        = string
  default     = "adk-assessment-agent"
}

variable "container_image" {
  description = "Container image URI for the agent service."
  type        = string
  default     = "us-central1-docker.pkg.dev/your-gcp-project-id/agents/adk-agent:latest"
}

variable "secret_id" {
  description = "Secret Manager secret ID used by the agent."
  type        = string
  default     = "agent-api-key"
}
