terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.30"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_service_account" "agent_runtime" {
  account_id   = "meal-planner-agent-sa"
  display_name = "School Meal Planner Agent Runtime SA"
}

resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "gemini-api-key"

  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "agent_secret_access" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_runtime.email}"
}

resource "google_firestore_database" "meal_planner_state" {
  name        = "(default)"
  location_id = var.region
  type        = "FIRESTORE_NATIVE"
}

resource "google_artifact_registry_repository" "agent_images" {
  location      = var.region
  repository_id = var.service_name
  description   = "Container images for the School Meal Planner ADK agent."
  format        = "DOCKER"
}
