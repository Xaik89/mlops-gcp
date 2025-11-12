variable "gcp_project_id" {
  description = "The GCP project ID to deploy resources into."
  type        = string
}

variable "gcp_region" {
  description = "The GCP region to deploy resources into."
  type        = string
}

variable "gcp_zone" {
  description = "The GCP zone to deploy resources into."
  type        = string
}

variable "cluster_name" {
  description = "The name for the GKE cluster."
  type        = string
}

variable "artifact_registry_repo_name" {
  description = "The name for the Artifact Registry repository."
  type        = string
}

variable "gcs_bucket_name" {
  description = "The name for the GCS bucket for models."
  type        = string
}

variable "gcs_ml_data_bucket_name" {
  description = "The name for the GCS bucket for tabular ML data and artifacts."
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
