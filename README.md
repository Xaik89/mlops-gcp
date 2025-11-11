# End-to-End MLOps Skeleton for Model Serving on GCP

This project provides a complete, production-ready skeleton for deploying and serving machine learning models (specifically, YOLOv8) on Google Cloud Platform (GCP) using Kubernetes, NVIDIA Triton Inference Server, and a FastAPI backend. It includes Infrastructure as Code (IaC) with Terraform, automated CI/CD with GitHub Actions, and monitoring with Prometheus and Grafana.

## Features

- **Model Serving**: High-performance inference using NVIDIA Triton Inference Server with a TensorRT-optimized YOLOv8 model (runs on CPU or GPU).
- **Scalable Infrastructure**: All infrastructure is provisioned on GCP using Terraform, including a GKE cluster with CPU/GPU nodes, Artifact Registry, and a GCS bucket for model storage.
- **CI/CD Automation**: A GitHub Actions workflow automates the building of the backend Docker image and deployment to Kubernetes via Helm.
- **Environment-based Configuration**: Uses an `env` file to manage all environment-specific variables and secrets, making the skeleton easily reusable.
- **Custom Backend**: A FastAPI application handles pre-processing of input images and post-processing of model outputs.
- **Monitoring & Observability**: A pre-configured monitoring stack with Prometheus and Grafana provides immediate insights into model performance and resource utilization.
- **Testing**: Includes templates for performance testing (Locust) and data drift detection (Evidently AI).

## Project Structure

```
.
├── backend/                  # FastAPI application for pre/post-processing
├── infrastructure/           # Infrastructure as Code (Terraform for GCP, Helm for K8s)
│   ├── gcp/                  # Terraform configuration for GCP resources
│   └── kubernetes/           # Helm charts for Kubernetes deployments
├── models/                   # Model artifacts and conversion scripts
├── tests/                    # Performance and data drift tests
├── .github/workflows/        # GitHub Actions CI/CD workflows
├── env.example               # Template for environment variables
└── README.md
```

## Prerequisites

Before starting, ensure you have:

1. **GCP Account**: A Google Cloud Platform project with billing enabled.
2. **GitHub Account**: A GitHub repository to host the code and run Actions.
3. **Linux/macOS System**: For local development (Windows with WSL also works).

## Complete Setup Guide

### Step 1: Install Required Tools

#### 1.1 Install Google Cloud SDK (gcloud)

```bash
# For Linux
curl https://sdk.cloud.google.com | bash
exec -l $SHELL
gcloud init

# For macOS
brew install google-cloud-sdk
gcloud init
```

#### 1.2 Install Terraform

```bash
# Download and install Terraform
mkdir -p ~/bin
cd ~/bin
wget https://releases.hashicorp.com/terraform/1.6.0/terraform_1.6.0_linux_amd64.zip
unzip terraform_1.6.0_linux_amd64.zip
chmod +x terraform
rm terraform_1.6.0_linux_amd64.zip

# Add to PATH (add this to your ~/.bashrc or ~/.zshrc)
export PATH="$HOME/bin:$PATH"
```

#### 1.3 Install kubectl and GKE Auth Plugin

```bash
# Download kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
mkdir -p ~/bin
mv kubectl ~/bin/

# Add ~/bin to PATH permanently (choose your shell's config file)
# For bash:
echo 'export PATH="$HOME/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc

# For zsh:
# echo 'export PATH="$HOME/bin:$PATH"' >> ~/.zshrc
# source ~/.zshrc

# Install GKE auth plugin (required for GKE cluster access)
# Option 1: If gcloud was installed via installer script (recommended)
gcloud components install gke-gcloud-auth-plugin

# Option 2: If gcloud was installed via snap (snap doesn't support components)
# Download and install manually:
mkdir -p ~/bin
cd ~/bin
curl -O https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-linux-x86_64.tar.gz
tar -xzf google-cloud-cli-linux-x86_64.tar.gz
./google-cloud-sdk/bin/gcloud components install gke-gcloud-auth-plugin --quiet
cp ./google-cloud-sdk/bin/gke-gcloud-auth-plugin ~/bin/
chmod +x ~/bin/gke-gcloud-auth-plugin
rm -rf google-cloud-sdk google-cloud-cli-linux-x86_64.tar.gz

# Option 3: If gcloud was installed via apt package manager
sudo apt-get update
sudo apt-get install google-cloud-sdk-gke-gcloud-auth-plugin

# Verify installation
kubectl version --client
gke-gcloud-auth-plugin --version
```

#### 1.4 Install Helm

```bash
# For Linux
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# For macOS
brew install helm
```

#### 1.5 Install Docker

```bash
# For Linux (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install docker.io
sudo systemctl start docker
sudo systemctl enable docker

# For macOS
brew install docker
```

#### 1.6 Install Python 3.11+

```bash
# Verify Python version
python3 --version  # Should be 3.11 or higher

# If not installed, install Python 3.11
# For Linux
sudo apt-get install python3.11 python3.11-pip

# For macOS
brew install python@3.11
```

### Step 2: Configure GCP Project and Authentication

#### 2.1 Create or Select a GCP Project

1. Go to [GCP Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Note your **Project ID** (not the project name - it usually ends with a number, e.g., `mlops-e2e-477618`)
4. Enable billing for the project

#### 2.2 Enable Required APIs

Enable the following APIs in your GCP project:

```bash
# Set your project ID
export GCP_PROJECT_ID="your-project-id"

# Enable required APIs
gcloud services enable container.googleapis.com \
    artifactregistry.googleapis.com \
    storage-component.googleapis.com \
    cloudresourcemanager.googleapis.com \
    --project=$GCP_PROJECT_ID
```

#### 2.3 Create a Service Account

1. Go to **IAM & Admin** > **Service Accounts** in GCP Console
2. Click **Create Service Account**
3. Name it `mlops-service-account`
4. Grant the following roles:
   - `Kubernetes Engine Admin`
   - `Storage Admin`
   - `Artifact Registry Admin`
   - `Service Account User`
5. Click **Done**
6. Click on the created service account > **Keys** tab > **Add Key** > **Create new key** > **JSON**
7. Download the JSON key file and save it as `service-account-key.json` in the project root

#### 2.4 Authenticate with GCP

```bash
# Authenticate with your personal GCP account
gcloud auth login your-email@gmail.com

# Set the active account (if you have multiple)
gcloud config set account your-email@gmail.com

# Set your project
gcloud config set project $GCP_PROJECT_ID

# Verify access
gcloud projects describe $GCP_PROJECT_ID
```

### Step 3: Configure Local Environment

#### 3.1 Clone the Repository

```bash
git clone https://github.com/your-username/mlops-gcp.git
cd mlops-gcp
```

#### 3.2 Create Environment Configuration

```bash
# Copy the example env file
cp env.example env

# Edit the env file with your values
nano env  # or use your preferred editor
```

Update the following variables in `env`:

```bash
# GCP Configuration
export GCP_PROJECT_ID="your-actual-project-id"  # e.g., "mlops-e2e-477618"
export GCP_REGION="us-central1"
export GCP_ZONE="us-central1-c"

# GKE Cluster Configuration
export GKE_CLUSTER_NAME="mlops-e2e-cluster"

# GCS Bucket for Models (must be globally unique)
export GCS_BUCKET_NAME="your-project-id-models"  # e.g., "mlops-e2e-477618-models"

# Artifact Registry Configuration
export ARTIFACT_REGISTRY_REPO="mlops-e2e-repo"
export BACKEND_IMAGE_NAME="backend"

# Service Account Key Path
export GOOGLE_APPLICATION_CREDENTIALS="service-account-key.json"
```

**Important**: Make sure your `GCP_PROJECT_ID` matches exactly what you see in `gcloud projects list`. The project ID often includes numbers at the end.

#### 3.3 Verify Environment Variables

```bash
# Load environment variables
source env

# Verify they're set correctly
echo "Project: $GCP_PROJECT_ID"
echo "Region: $GCP_REGION"
echo "Zone: $GCP_ZONE"
echo "Bucket: $GCS_BUCKET_NAME"
```

### Step 4: Provision Infrastructure with Terraform

#### 4.1 Initialize Terraform

```bash
# Make sure you've sourced your env file
source env

# Navigate to Terraform directory
cd infrastructure/gcp

# Initialize Terraform
terraform init
```

#### 4.2 Review Terraform Plan

```bash
# Review what will be created
terraform plan
```

You should see it will create:
- GKE Cluster
- CPU Node Pool (or GPU if configured)
- GCS Bucket
- Artifact Registry Repository

#### 4.3 Apply Terraform Configuration

```bash
# Create the infrastructure (this takes 5-10 minutes)
terraform apply

# Type 'yes' when prompted, or use:
terraform apply -auto-approve
```

**Note**: If you encounter GPU availability issues, the configuration defaults to CPU nodes. TensorRT models can run on CPU (slower but functional for testing).

#### 4.4 Verify Infrastructure

```bash
# Verify cluster was created
gcloud container clusters list --project=$GCP_PROJECT_ID

# Verify bucket was created
gsutil ls -b gs://$GCS_BUCKET_NAME

# Verify Artifact Registry was created
gcloud artifacts repositories list --location=$GCP_REGION --project=$GCP_PROJECT_ID
```

### Step 5: Configure kubectl

```bash
# Get cluster credentials
gcloud container clusters get-credentials $GKE_CLUSTER_NAME \
    --zone=$GCP_ZONE \
    --project=$GCP_PROJECT_ID

# Verify connection
kubectl get nodes
```

You should see your node(s) listed.

### Step 6: Convert and Upload Model

#### 6.1 Convert Model to TensorRT Format

**Option A: If you have a GPU locally:**

```bash
# Install dependencies
pip install -r models/requirements.txt

# Convert your custom YOLO model
# Edit models/convert_to_trt.py to point to your model file
python models/convert_to_trt.py
```

**Option B: If you don't have a GPU:**

You can use a pre-converted model or convert it on a GCP VM with GPU. For now, you can skip this step and use a placeholder model structure.

#### 6.2 Upload Model to GCS

```bash
# Make sure you've sourced your env file
source env

# Upload model files
gsutil -m cp -r models/yolov8n gs://$GCS_BUCKET_NAME/

# Verify upload
gsutil ls -r gs://$GCS_BUCKET_NAME/
```

### Step 7: Set up GitHub Repository Secrets

For the CI/CD pipeline to work, add the following secrets to your GitHub repository:

1. Go to your GitHub repository
2. Navigate to **Settings** > **Secrets and variables** > **Actions**
3. Click **New repository secret** and add each of the following:

- `GCP_PROJECT_ID`: Your GCP project ID (e.g., `mlops-e2e-477618`)
- `GCP_ZONE`: Your GCP zone (e.g., `us-central1-c`)
- `GCP_REGION`: Your GCP region (e.g., `us-central1`)
- `GKE_CLUSTER_NAME`: Your GKE cluster name (e.g., `mlops-e2e-cluster`)
- `GCS_BUCKET_NAME`: Your GCS bucket name (e.g., `mlops-e2e-477618-models`)
- `ARTIFACT_REGISTRY_REPO`: Your Artifact Registry repo name (e.g., `mlops-e2e-repo`)
- `BACKEND_IMAGE_NAME`: Backend image name (e.g., `backend`)
- `GCP_KEY_FILE`: Paste the **entire content** of your `service-account-key.json` file

**Note on Permissions**: 
- The service account needs basic GKE permissions to deploy Triton and Backend (which are included by default).
- For monitoring to deploy automatically via CI/CD, the service account needs cluster-admin permissions (see Step 8.4 for details).
- If monitoring deployment fails in CI/CD, the workflow will still succeed - Triton and Backend will deploy correctly.

### Step 8: Deploy Applications

#### 8.1 Create GCS Authentication Secret

```bash
# Create Kubernetes secret for GCS access
kubectl create secret generic gcs-sa-key \
    --from-file=gcp-credentials.json=service-account-key.json
```

#### 8.2 Deploy Triton Inference Server

```bash
# Deploy Triton with Helm
helm upgrade --install triton ./infrastructure/kubernetes/triton \
    --set modelRepository.gcsBucket=$GCS_BUCKET_NAME \
    --set gcsAuthSecret=gcs-sa-key

# Wait for Triton to be ready
kubectl wait --for=condition=available --timeout=300s deployment/triton
```

#### 8.3 Deploy Backend Service

```bash
# Build and push backend image (first time, or use CI/CD)
# For local testing, you can build and push manually:
export IMAGE_TAG="latest"
export IMAGE_NAME="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/$BACKEND_IMAGE_NAME:$IMAGE_TAG"

# Authenticate Docker
gcloud auth configure-docker $GCP_REGION-docker.pkg.dev

# Build and push
docker build -t $IMAGE_NAME ./backend
docker push $IMAGE_NAME

# Deploy backend
helm upgrade --install backend ./infrastructure/kubernetes/backend \
    --set image.repository=$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/$BACKEND_IMAGE_NAME \
    --set image.tag=$IMAGE_TAG \
    --set tritonReleaseName=triton
```

#### 8.4 Deploy Monitoring Stack

**Important**: The monitoring stack (Prometheus/Grafana) requires cluster-admin permissions to create ClusterRoles. The CI/CD pipeline will attempt to deploy monitoring but won't fail if it lacks permissions. You can deploy it manually with proper permissions.

**Option A: Deploy Manually (Recommended for CI/CD)**

If your service account doesn't have cluster-admin permissions, deploy monitoring manually:

```bash
# Add Helm repositories
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update

# Build dependencies for monitoring chart
cd ./infrastructure/kubernetes/monitoring
helm dependency build
cd ../..

# Deploy monitoring (requires cluster-admin permissions)
helm upgrade --install monitoring ./infrastructure/kubernetes/monitoring \
    --namespace monitoring \
    --create-namespace
```

**Option B: Grant Cluster-Admin to Service Account (For CI/CD)**

If you want monitoring to deploy automatically via CI/CD, grant cluster-admin permissions to your service account:

```bash
# Get your service account email from the GCP_KEY_FILE secret
# Extract the client_email from your service-account-key.json:
SERVICE_ACCOUNT_EMAIL=$(cat service-account-key.json | jq -r '.client_email')

# Grant cluster-admin role
kubectl create clusterrolebinding github-actions-cluster-admin \
  --clusterrole=cluster-admin \
  --user=$SERVICE_ACCOUNT_EMAIL

# Note: This grants full cluster access. Consider using a more restrictive role
# if security is a concern. You can create a custom role with only the needed
# permissions: container.clusterRoles.delete, container.clusterRoles.create, etc.
```

**Note**: The CI/CD workflow will continue successfully even if monitoring deployment fails. Triton and Backend will still deploy correctly.

### Step 9: Access Services

#### 9.1 Access Grafana Dashboard

```bash
# Get Grafana admin password
kubectl get secret --namespace monitoring monitoring-grafana \
    -o jsonpath="{.data.admin-password}" | base64 --decode ; echo

# Port-forward Grafana service
kubectl port-forward --namespace monitoring svc/monitoring-grafana 8080:80
```

Open `http://localhost:8080` in your browser and log in with:
- Username: `admin`
- Password: (from the command above)

#### 9.2 Test API Endpoint

```bash
# Port-forward backend service
kubectl port-forward svc/backend 8000:8080

# In another terminal, test the API
curl -X POST -F "file=@/path/to/your/image.jpg" http://localhost:8000/invocations
```

#### 9.3 Access Evidently UI (Data Drift Monitoring)

```bash
# Deploy Evidently UI (if not already deployed)
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set ui.demoProjects=true

# Port-forward Evidently UI service (using port 8001 to avoid conflict with backend on 8000)
kubectl port-forward svc/evidently-ui 8001:8000
```

Open `http://localhost:8001` in your browser to access the Evidently UI.

**Note:** The first startup takes 2-3 minutes as Evidently installs dependencies. Check pod status with:
```bash
kubectl get pods -l app.kubernetes.io/name=evidently-ui
```

#### 9.4 Check Service Status

```bash
# Check all pods
kubectl get pods

# Check services
kubectl get services

# Check Triton logs
kubectl logs -f deployment/triton

# Check backend logs
kubectl logs -f deployment/backend
```

### Step 10: Run CI/CD Pipeline

Once everything is set up locally, you can use the CI/CD pipeline:

```bash
# Commit and push your changes
git add .
git commit -m "Initial deployment"
git push origin main
```

This will automatically trigger the GitHub Actions workflow which will:
1. Build the backend Docker image
2. Push it to Artifact Registry
3. Deploy Triton and Backend to the cluster
4. Attempt to deploy Monitoring (may require cluster-admin permissions - see Step 8.4)

**Note**: If monitoring deployment fails due to missing permissions, the workflow will still succeed. Triton and Backend will deploy correctly, and you can deploy monitoring manually (see Step 8.4).

## Running Tests

### Performance Testing

```bash
# Install dependencies
pip install -r tests/performance/requirements.txt

# Run load test (make sure backend is port-forwarded)
locust -f tests/performance/test_load.py --host http://localhost:8000
```

Open `http://localhost:8089` in your browser to access the Locust web interface.

### Data Drift Testing

```bash
# Install dependencies
cd tests/data_drift
virtualenv venv
source venv/bin/activate
pip install -r requirements.txt

# Run drift detection test
python test_yolo_drift_real.py
```

This will generate `data_drift_report.html` with drift analysis.

**Access Evidently UI:** See Step 9.3 for accessing the Evidently UI web interface for interactive data drift monitoring.

## Troubleshooting

### Common Issues

1. **Terraform authentication errors**: Make sure you've authenticated with `gcloud auth login` and set `GOOGLE_APPLICATION_CREDENTIALS`

2. **GPU node pool creation fails**: This usually means GPU quota or availability issues. The configuration defaults to CPU nodes which work fine for testing.

3. **kubectl connection errors**: Run `gcloud container clusters get-credentials` again to refresh credentials.

4. **Model not loading in Triton**: Check that:
   - Model files are uploaded to GCS bucket
   - GCS secret is created correctly
   - Triton logs show model loading: `kubectl logs deployment/triton`

5. **Backend can't connect to Triton**: Verify Triton service name matches in backend Helm values.

## CPU vs GPU Configuration

This skeleton is configured to use **CPU nodes by default** due to GPU availability constraints. TensorRT models can run on CPU (though slower).

To switch to GPU:
1. Update `infrastructure/gcp/main.tf` to use GPU node pool
2. Update `infrastructure/kubernetes/triton/values.yaml` to request GPU resources
3. Update `models/yolov8n/config.pbtxt` to use `KIND_GPU` instead of `KIND_CPU`

## Next Steps

- Customize the model conversion script for your specific YOLO model
- Add more comprehensive monitoring dashboards
- Implement A/B testing for model versions
- Set up autoscaling for the backend service
- Configure custom domains and SSL certificates

## Contributing

This is a skeleton project designed to be customized. Feel free to:
- Add your own models and configurations
- Extend the monitoring setup
- Add more comprehensive tests
- Improve the CI/CD pipeline

## License

[Add your license here]
