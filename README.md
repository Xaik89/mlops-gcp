# End-to-End MLOps Skeleton for Model Serving on GCP

This project provides a complete, production-ready skeleton for deploying and serving machine learning models (specifically, YOLOv8) on Google Cloud Platform (GCP) using Kubernetes, NVIDIA Triton Inference Server, and a FastAPI backend. It includes Infrastructure as Code (IaC) with Terraform, automated CI/CD with GitHub Actions, and monitoring with Prometheus and Grafana.

## Features

- **Model Serving**: High-performance inference using NVIDIA Triton Inference Server with a TensorRT-optimized YOLOv8 model.
- **Scalable Infrastructure**: All infrastructure is provisioned on GCP using Terraform, including a GKE cluster with GPU nodes, Artifact Registry, and a GCS bucket for model storage.
- **CI/CD Automation**: A GitHub Actions workflow automates the building of the backend Docker image and deployment to Kubernetes via Helm.
- **Environment-based Configuration**: Uses a `.env` file to manage all environment-specific variables and secrets, making the skeleton easily reusable.
- **Custom Backend**: A FastAPI application handles pre-processing of input images and post-processing of model outputs.
- **Monitoring & Observability**: A pre-configured monitoring stack with Prometheus and Grafana provides immediate insights into model performance and GPU utilization.
- **Testing**: Includes templates for performance testing (Locust) and data drift detection (Evidently AI).

## Project Structure

```
.
├── backend/                  # FastAPI application for pre/post-processing
├── infrastructure/           # Infrastructure as Code (Terraform for GCP, Helm for K8s)
├── models/                   # Model artifacts and conversion scripts
├── tests/                    # Performance and data drift tests
└── README.md
```

## Prerequisites

1.  **GCP Account**: A Google Cloud Platform project with billing enabled.
2.  **gcloud CLI**: The Google Cloud SDK installed and configured.
3.  **Terraform**: Terraform CLI installed.
4.  **kubectl**: Kubernetes command-line tool installed.
5.  **Helm**: The Kubernetes package manager installed.
6.  **GitHub Account**: A GitHub repository to host the code and run Actions.
7.  **Docker**: Docker installed locally for building images.
8.  **Python 3.11+** and `pip`.

## Step-by-Step Setup Guide

### 1. Configure Your Local Environment

First, create a `.env` file from the provided example:
```bash
cp .env.example .env
```
Now, open the `.env` file and customize the variables for your GCP project, desired region, cluster name, etc.

### 2. Configure GCP Authentication

- Create a GCP Service Account with the following roles:
  - `Kubernetes Engine Admin`
  - `Storage Admin`
  - `Artifact Registry Admin`
- Download the JSON key file for this service account. This key is required for both local development and the CI/CD pipeline.

### 3. Set up GitHub Repository Secrets

For the CI/CD pipeline to work, you must add the variables from your `.env` file as secrets to your GitHub repository.

In your GitHub repository, go to `Settings` > `Secrets and variables` > `Actions` and add the following repository secrets:
- `GCP_PROJECT_ID`: The ID of your GCP project.
- `GCP_ZONE`: The GCP zone, e.g., `us-central1-c`.
- `GCP_REGION`: The GCP region, e.g., `us-central1`.
- `GKE_CLUSTER_NAME`: The name for your GKE cluster.
- `GCS_BUCKET_NAME`: The globally unique name for your GCS bucket.
- `ARTIFACT_REGISTRY_REPO`: The name for your Artifact Registry repo.
- `BACKEND_IMAGE_NAME`: The name for the backend Docker image.
- `GCP_KEY_FILE`: Paste the **entire content** of your GCP service account JSON key file here.

### 4. Provision Infrastructure with Terraform

Load the environment variables from your `.env` file into your current shell session:
```bash
source .env
```

Navigate to the Terraform directory and initialize it:
```bash
cd infrastructure/gcp
terraform init
```

Now, apply the Terraform configuration. It will automatically use the `TF_VAR_...` variables from your environment.
```bash
terraform apply
```

### 5. Convert and Upload the Model

First, install the Python dependencies for the model conversion script:
```bash
pip install -r models/requirements.txt
```

Run the conversion script. This requires a local NVIDIA GPU with CUDA and TensorRT installed.
```bash
python models/convert_to_trt.py
```

Upload the generated model files to your GCS bucket. Make sure you have sourced your `.env` file first.
```bash
# The GCS_BUCKET_NAME variable is loaded from your .env file
gsutil -m cp -r models/yolov8n gs://$GCS_BUCKET_NAME/
```

### 6. Run the CI/CD Pipeline

Commit and push all your code to the `main` branch of your GitHub repository.
```bash
git add .
git commit -m "Initial project setup"
git push origin main
```
This will automatically trigger the GitHub Actions workflow defined in `.github/workflows/main.yml`, which will use the secrets you configured in Step 3.

The workflow will:
1.  Build the backend Docker image.
2.  Push the image to your Artifact Registry.
3.  Deploy Triton, the backend, and the monitoring stack to your GKE cluster using Helm.

### 6. Accessing the Services

- **Grafana**: To access the Grafana dashboard, port-forward the Grafana service:
  ```bash
  # Get the admin password
  kubectl get secret --namespace monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 --decode ; echo

  # Port-forward the service
  kubectl port-forward --namespace monitoring svc/monitoring-grafana 8080:80
  ```
  Open `http://localhost:8080` in your browser. Log in with username `admin` and the password from the first command.

- **API**: To test the prediction endpoint, you can port-forward the backend service:
  ```bash
  kubectl port-forward svc/backend 8000:8080
  ```
  Then, send a request with a tool like `curl`:
  ```bash
  curl -X POST -F "file=@/path/to/your/image.jpg" http://localhost:8000/invocations
  ```

## Running Tests

- **Performance Test**:
  ```bash
  pip install -r tests/performance/requirements.txt
  locust -f tests/performance/test_load.py --host http://localhost:8000
  ```
  (Assumes you are port-forwarding the backend service).

- **Data Drift Test**:
  ```bash
  pip install -r tests/data_drift/requirements.txt
  python tests/data_drift/test_data_drift.py
  ```
  This will generate `data_drift_report.html`.
