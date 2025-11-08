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
  # a GPU node pool. So we create the smallest possible default node pool and remove it.
  remove_default_node_pool = true
  initial_node_count       = 1

  network    = "default"
  subnetwork = "default"
}

resource "google_container_node_pool" "gpu_node_pool" {
  name       = "gpu-node-pool"
  location   = var.gcp_zone
  cluster    = google_container_cluster.primary.name
  node_count = 1

  node_config {
    machine_type = "n1-standard-4"
    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform"
    ]

    guest_accelerator {
      type  = var.gpu_type
      count = var.gpu_count
    }

    # Install NVIDIA drivers
    metadata = {
      install-gpu-driver = "True"
    }
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }

  # Needed for the NVIDIA driver installation
  lifecycle {
    ignore_changes = [node_config.metadata]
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
