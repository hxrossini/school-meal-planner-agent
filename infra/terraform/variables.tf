variable "project_id" {
  description = "Google Cloud project ID for deploying the School Meal Planner agent."
  type        = string
}

variable "region" {
  description = "GCP region for runtime and storage resources."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Name of the Cloud Run service and service account."
  type        = string
  default     = "school-meal-planner-agent"
}
