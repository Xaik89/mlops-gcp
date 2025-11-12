terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 4.0.0"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
  zone    = var.gcp_zone
}

# GKE Cluster
resource "google_container_cluster" "primary" {
  name     = var.cluster_name
  location = var.gcp_zone

  # We can't create a cluster with no node pool defined, but we want to only use
  # a CPU node pool. So we create the smallest possible default node pool and remove it.
  remove_default_node_pool = true
  initial_node_count       = 1

  network    = "default"
  subnetwork = "default"
}

resource "google_container_node_pool" "cpu_node_pool" {
  name       = "cpu-node-pool"
  location   = var.gcp_zone
  cluster    = google_container_cluster.primary.name
  node_count = 2  # Increased from 1 to 2 for more CPU capacity

  node_config {
    machine_type = "e2-standard-4"  # CPU-only machine type
    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform"
    ]
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }
}

# Artifact Registry
resource "google_artifact_registry_repository" "repo" {
  location      = var.gcp_region
  repository_id = var.artifact_registry_repo_name
  description   = "Docker repository for mlops-e2e-skeleton"
  format        = "DOCKER"
}

# GCS Bucket for models
resource "google_storage_bucket" "model_bucket" {
  name          = var.gcs_bucket_name
  location      = var.gcp_region
  force_destroy = true # Not recommended for production

  uniform_bucket_level_access = true
}

# GCS Bucket for tabular ML data and artifacts
resource "google_storage_bucket" "ml_data_bucket" {
  name          = var.gcs_ml_data_bucket_name
  location      = var.gcp_region
  force_destroy = true # Not recommended for production

  uniform_bucket_level_access = true

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type = "Delete"
    }
  }
}
