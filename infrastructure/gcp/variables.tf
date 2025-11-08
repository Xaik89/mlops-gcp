variable "gcp_project_id" {
  description = "The GCP project ID to deploy resources into."
  type        = string
}

variable "gcp_region" {
  description = "The GCP region to deploy resources into."
  type        = string
  default     = "us-central1"
}

variable "gcp_zone" {
  description = "The GCP zone to deploy resources into."
  type        = string
  default     = "us-central1-c"
}

variable "cluster_name" {
  description = "The name for the GKE cluster."
  type        = string
  default     = "mlops-e2e-cluster"
}

variable "artifact_registry_repo_name" {
  description = "The name for the Artifact Registry repository."
  type        = string
  default     = "mlops-e2e-repo"
}

variable "gcs_bucket_name" {
  description = "The name for the GCS bucket for models."
  type        = string
}

variable "gpu_type" {
  description = "The type of GPU to use for the node pool."
  type        = string
  default     = "nvidia-tesla-t4"
}

variable "gpu_count" {
  description = "The number of GPUs per node."
  type        = number
  default     = 1
}
