# MLOps YOLOv8 Serving on GCP

Production-ready ML inference system for YOLOv8 on Google Cloud Platform using Kubernetes, Triton Inference Server, and FastAPI.

## 🚀 Features

- **High-Performance Inference**: NVIDIA Triton with ONNX-optimized YOLOv8 on CPU
- **Auto-Scaling Infrastructure**: GKE cluster provisioned via Terraform
- **Monitoring**: Prometheus + Grafana dashboards
- **Data Drift Detection**: Evidently AI integration
- **CI/CD**: GitHub Actions for automated deployments

## 📁 Project Structure

```
├── backend/              # FastAPI app (pre/post-processing)
├── infrastructure/
│   ├── gcp/             # Terraform (GKE, GCS, Artifact Registry)
│   └── kubernetes/      # Helm charts (Triton, Backend, Monitoring, Evidently)
├── models/              # YOLO model and conversion scripts
├── tests/
│   ├── performance/     # Load testing with Locust
│   └── data_drift/      # Evidently drift detection
└── .github/workflows/   # CI/CD automation
```

## 🛠️ Quick Setup

### Prerequisites

- GCP account with billing enabled
- `gcloud`, `terraform`, `kubectl`, `helm` installed
- Python 3.11+

### 1. Configure GCP

```bash
# Enable APIs
gcloud services enable container.googleapis.com \
    artifactregistry.googleapis.com \
    storage-component.googleapis.com

# Create service account with roles:
# - Kubernetes Engine Admin
# - Storage Admin
# - Artifact Registry Admin
# Download JSON key as service-account-key.json
```

### 2. Set Environment Variables

```bash
cp env.example env
# Edit env with your GCP project ID, region, bucket name
source env
```

### 3. Provision Infrastructure

```bash
cd infrastructure/gcp
terraform init
terraform apply
cd ../..

# Configure kubectl
gcloud container clusters get-credentials $GKE_CLUSTER_NAME \
    --zone=$GCP_ZONE --project=$GCP_PROJECT_ID
```

### 4. Prepare Model

```bash
cd models
pip install -r requirements.txt

# Place your model.pt in models/yolov8n/1/
# Convert to ONNX
python convert_to_onnx.py

# Upload to GCS
gsutil -m cp -r yolov8n gs://$GCS_BUCKET_NAME/
cd ..
```

### 5. Deploy Services

```bash
# Create GCS secret
kubectl create secret generic gcs-sa-key \
    --from-file=gcp-credentials.json=service-account-key.json

# Deploy Triton
helm upgrade --install triton ./infrastructure/kubernetes/triton \
    --set modelRepository.gcsBucket=$GCS_BUCKET_NAME \
    --set gcsAuthSecret=gcs-sa-key

# Build & deploy backend
export IMAGE_TAG="latest"
export IMAGE_NAME="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/$BACKEND_IMAGE_NAME:$IMAGE_TAG"

gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
docker build -t $IMAGE_NAME ./backend
docker push $IMAGE_NAME

helm upgrade --install backend ./infrastructure/kubernetes/backend \
    --set image.repository=$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/$BACKEND_IMAGE_NAME \
    --set image.tag=$IMAGE_TAG \
    --set tritonReleaseName=triton

# Deploy monitoring
cd infrastructure/kubernetes/monitoring
helm dependency build
cd ../../..
helm upgrade --install monitoring ./infrastructure/kubernetes/monitoring \
    --namespace monitoring --create-namespace

# Deploy Evidently UI
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set ui.demoProjects=false \
    --set persistence.enabled=true
```

## 🧪 Testing

### Access Services

```bash
# Backend API
kubectl port-forward svc/backend 8000:8080
curl -X POST -F "file=@test.jpg" http://localhost:8000/invocations

# Grafana (default: admin/prom-operator)
kubectl get secret --namespace monitoring monitoring-grafana \
    -o jsonpath="{.data.admin-password}" | base64 --decode
kubectl port-forward --namespace monitoring svc/monitoring-grafana 3000:80

# Evidently UI
kubectl port-forward svc/evidently-ui 8001:8000
```

### Performance Testing

```bash
cd tests/performance
pip install -r requirements.txt

# Set test image (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg

# Run load test
locust -f test_load.py --host http://localhost:8000 \
    --users 5 --spawn-rate 2 --run-time 30s --headless
```

### Data Drift Testing

```bash
cd tests/data_drift
pip install -r requirements.txt

# Set test image (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg
export BACKEND_URL=http://localhost:8000

python test_yolo_drift_real.py
```

## 🔄 CI/CD

GitHub Actions automatically builds and deploys on push to `main`. Configure these secrets:

- `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_ZONE`
- `GKE_CLUSTER_NAME`, `GCS_BUCKET_NAME`
- `ARTIFACT_REGISTRY_REPO`, `BACKEND_IMAGE_NAME`
- `GCP_KEY_FILE` (entire service account JSON)

## 📊 Monitoring & Observability

**Prometheus Metrics**: Backend exposes `/metrics` with:
- Request count, duration, errors
- Inference latency
- Triton connection errors

**Grafana Dashboards**: Pre-configured dashboard in `infrastructure/kubernetes/monitoring/mlops-dashboard.json`

**Evidently Data Drift**:
- Backend auto-collects prediction features
- Reports generated every 50 predictions
- View in Evidently UI

## 🔧 Configuration

### Environment Variables (backend)

- `TRITON_URL`: Triton server endpoint (default: `triton:8000`)
- `EVIDENTLY_WORKSPACE`: Workspace path (default: `/workspace`)
- `EVIDENTLY_PROJECT_ID`: Project ID for drift reports
- `EVIDENTLY_BATCH_SIZE`: Report frequency (default: 50)
- `EVIDENTLY_MAX_SAMPLES`: Max samples in memory (default: 1000)

### Model Configuration

Edit `models/yolov8n/config.pbtxt` to customize:
- Instance count (parallelism)
- Max batch size
- Dynamic batching settings

## 🐛 Troubleshooting

**Triton not loading model**: Check `kubectl logs deployment/triton` and verify GCS bucket has correct structure

**Backend connection errors**: Verify Triton service name matches deployment: `kubectl get svc`

**kubectl auth issues**: Refresh credentials with `gcloud container clusters get-credentials`

**Evidently reports not appearing**: Ensure both backend and UI use same PVC, check logs

## 📝 Notes

- **CPU-optimized**: Uses ONNX Runtime on CPU nodes (e2-standard-4)
- **Terraform state**: Should be stored remotely (S3, GCS) for production
- **Test images**: Set `TEST_IMAGE_PATH` env var or tests will use dummy images
- **GPU support**: Not configured by default, see `models/config.pbtxt` and Terraform to enable

## 📄 License

MIT
