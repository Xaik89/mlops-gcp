# MLOps End-to-End Examples on GCP

Production-ready ML systems demonstrating complete MLOps pipelines on Google Cloud Platform using Kubernetes, featuring both computer vision and tabular ML use cases.

## 🚀 Features

### Computer Vision Pipeline (YOLOv8)
- **High-Performance Inference**: NVIDIA Triton with ONNX-optimized YOLOv8 on CPU
- **Auto-Scaling Infrastructure**: GKE cluster provisioned via Terraform
- **Monitoring**: Prometheus + Grafana dashboards
- **Data Drift Detection**: Evidently AI integration for vision models

### Tabular ML Pipeline (Iris Classification)
- **Complete ML Lifecycle**: Data ingestion → Training → Deployment → Monitoring → Retraining
- **Workflow Orchestration**: Apache Airflow for data pipelines and retraining automation
- **Experiment Tracking**: MLFlow with PostgreSQL backend and GCS artifact storage
- **Model Serving**: FastAPI service with automatic model loading from MLFlow registry
- **Drift Monitoring**: Evidently AI for data and concept drift detection
- **Automated Retraining**: Triggered by drift thresholds with model comparison
- **Event Streaming**: Apache Kafka for real-time event processing and email notifications

## ⚡ Quick Start: Activate Training Pipeline

**Prerequisites**: GKE cluster running with all services deployed (see [Setup](#-quick-setup) below).

### Train Your First Model (2 minutes)

```bash
# 1. Verify services are running
make check-dashboards

# 2. Train Iris model and register in MLFlow
kubectl run python-trainer --rm -i --restart=Never --image=python:3.10-slim --command -- bash -c "
pip install --quiet scikit-learn==1.3.0 mlflow==2.9.2 pandas && 
python3 << 'PYTHON_SCRIPT'
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

iris = load_iris()
X, y = iris.data, iris.target
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

mlflow.set_tracking_uri('http://mlflow:5000')
mlflow.set_experiment('iris_classification')

with mlflow.start_run(run_name='iris_rf_production'):
    mlflow.log_param('model_type', 'RandomForest')
    mlflow.log_param('n_estimators', 100)
    model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
    model.fit(X_train, y_train)
    accuracy = accuracy_score(y_test, model.predict(X_test))
    mlflow.log_metric('accuracy', accuracy)
    mlflow.sklearn.log_model(model, 'model', registered_model_name='iris_classifier')
    print(f'✅ Model trained! Accuracy: {accuracy:.4f}')

client = MlflowClient('http://mlflow:5000')
versions = client.search_model_versions(\\"name='iris_classifier'\\")
latest = sorted(versions, key=lambda x: int(x.version), reverse=True)[0]
client.transition_model_version_stage(name='iris_classifier', version=latest.version, stage='Production', archive_existing_versions=True)
print(f'✅ Model v{latest.version} promoted to Production!')
PYTHON_SCRIPT
"

# 3. Scale up ML Service to use the model
kubectl scale deployment ml-service --replicas=1

# 4. Wait for service to be ready
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=ml-service --timeout=60s

# 5. Test predictions
kubectl port-forward svc/ml-service 8082:8080 &
sleep 3
curl -X POST http://localhost:8082/predict \
  -H "Content-Type: application/json" \
  -d '{
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
  }'

# Expected output: {"predicted_class":0,"predicted_class_name":"setosa",...}
```

### View Your Model in MLFlow UI

```bash
kubectl port-forward svc/mlflow 5000:5000 &
open http://localhost:5000  # View experiments and registered models
```

**✅ Done!** Your ML pipeline is now active with:
- ✅ Model trained and registered in MLFlow
- ✅ Model promoted to Production stage  
- ✅ ML Service serving predictions
- ✅ All dashboards accessible

**Next Steps**: 
- See [ml-pipeline/README.md](ml-pipeline/README.md) for advanced training options
- Check [TRAINING_ACTIVATION_SUMMARY.md](TRAINING_ACTIVATION_SUMMARY.md) for troubleshooting
- Set up Airflow-based training: [PIPELINE_ACTIVATION_GUIDE.md](PIPELINE_ACTIVATION_GUIDE.md)

## 📊 Dashboards & UIs

The system provides multiple web-based dashboards for monitoring, managing, and observing your ML pipelines.

**🚀 Quick Start:** Use the Makefile for easy dashboard access:
```bash
make check-dashboards    # Check which services are running
make port-forward-all    # Start all dashboards at once
make dashboard-urls      # Show all URLs
make stop-port-forward   # Stop all port-forwards
```

See [DASHBOARD_QUICK_START.md](DASHBOARD_QUICK_START.md) for complete Makefile documentation.

### 1. **Grafana** - Monitoring & Metrics Visualization
**Purpose:** Real-time monitoring, alerting, and performance metrics visualization

**Access:**
```bash
# Get admin password
kubectl get secret --namespace monitoring monitoring-grafana \
    -o jsonpath="{.data.admin-password}" | base64 --decode

# Port-forward
kubectl port-forward --namespace monitoring svc/monitoring-grafana 3000:80

# Open: http://localhost:3000
# Default user: admin
```

**What You'll Find:**
- **Vision Pipeline Dashboard**: YOLOv8 inference metrics, request rates, latencies, Triton health
- **ML Pipeline Dashboard**: Iris model predictions, drift scores, training metrics, Kafka events
- Pre-configured alerts for high error rates and drift detection
- System resource usage (CPU, memory, disk)

**Why Use It:** Primary operations dashboard - use this to monitor system health, identify performance issues, and respond to alerts.

---

### 2. **MLFlow UI** - Experiment Tracking & Model Registry
**Purpose:** ML experiment tracking, model versioning, and model registry management

**Access:**
```bash
# Port-forward
kubectl port-forward svc/mlflow 5000:5000

# Open: http://localhost:5000
# No authentication required
```

**What You'll Find:**
- All training experiments with hyperparameters and metrics
- Model comparison and selection
- Model registry with Production/Staging/Archived stages
- Training artifacts (models, plots, datasets)
- Model lineage and versioning history

**Why Use It:** Use this to compare model experiments, select the best model, and promote models to production. Essential for the ML lifecycle.

---

### 3. **Airflow UI** - Workflow Orchestration
**Purpose:** Manage and monitor data pipelines and automated retraining workflows

**Access:**
```bash
# Port-forward
kubectl port-forward svc/airflow-webserver 8081:8080

# Open: http://localhost:8081
# Default credentials: admin / admin
```

**What You'll Find:**
- **DAGs (Directed Acyclic Graphs)**:
  - `data_ingestion`: Daily synthetic data generation and upload to GCS
  - `model_retraining`: Automated retraining triggered by drift detection
- DAG run history and logs
- Task execution timelines
- Manual DAG triggers
- Scheduler status and health

**Why Use It:** Monitor data pipeline executions, trigger manual retraining, debug failed tasks, and view pipeline schedules.

---

### 4. **Evidently UI** - Data & Model Drift Detection
**Purpose:** Interactive drift reports and data quality monitoring

**Access:**
```bash
# Port-forward
kubectl port-forward svc/evidently-ui 8001:8000

# Open: http://localhost:8001
# No authentication required
```

**What You'll Find:**
- **YOLOv8 Project**: Computer vision drift reports
  - Feature distribution changes over time
  - Image statistics drift
  - Batch-to-batch comparisons
- **Iris ML Project**: Tabular data drift reports
  - Feature drift analysis per column
  - Target drift (concept drift)
  - Statistical tests and visualizations
- Historical drift trends
- Detailed drift investigation tools

**Why Use It:** Deep-dive into what changed in your data. When Grafana alerts you to drift, come here to understand which features drifted and by how much.

---

### 5. **Prometheus UI** - Raw Metrics (Optional)
**Purpose:** Query raw metrics and debug metric collection

**Access:**
```bash
# Port-forward
kubectl port-forward --namespace monitoring svc/monitoring-prometheus-server 9090:9090

# Open: http://localhost:9090
# No authentication required
```

**What You'll Find:**
- Raw time-series metrics from all services
- PromQL query interface
- Metric exploration and debugging
- Target health status
- Alert rule configuration

**Why Use It:** For advanced users - query custom metrics, debug metric collection issues, or create custom PromQL queries for Grafana.

---

### Quick Access Summary

| Dashboard | Port | Default Credentials | Primary Use Case |
|-----------|------|---------------------|------------------|
| **Grafana** | 3000 | admin / (see command above) | Operations monitoring, alerting |
| **MLFlow** | 5000 | None | Experiment tracking, model registry |
| **Airflow** | 8081 | admin / admin | Pipeline orchestration, retraining |
| **Evidently** | 8001 | None | Drift analysis, data quality |
| **Prometheus** | 9090 | None | Raw metrics, debugging |

**Pro Tip:** Keep Grafana open for day-to-day monitoring. When you see an alert or anomaly, use the other dashboards to investigate:
1. **Alert in Grafana** → Check drift details in **Evidently**
2. **Need to retrain?** → Trigger retraining in **Airflow**
3. **Compare models** → Use **MLFlow** to select the best one
4. **Model promoted** → Watch new metrics appear in **Grafana**

---

## 📁 Project Structure

```
├── backend/                      # FastAPI app (YOLOv8 pre/post-processing)
├── ml-service/                   # FastAPI app (Iris classification serving)
├── ml-pipeline/                  # Complete tabular ML pipeline
│   ├── data/                    # Data generation and GCS utilities
│   ├── training/                # Training scripts with MLFlow
│   ├── deployment/              # Model promotion and deployment
│   └── monitoring/              # Drift analysis and monitoring
├── infrastructure/
│   ├── gcp/                     # Terraform (GKE, GCS, Artifact Registry)
│   └── kubernetes/              # Helm charts
│       ├── backend/            # YOLOv8 backend
│       ├── triton/             # Triton Inference Server
│       ├── ml-service/         # Iris ML service
│       ├── mlflow/             # MLFlow with PostgreSQL
│       ├── airflow/            # Airflow with DAGs
│       ├── kafka/              # Kafka + Zookeeper
│       ├── event-consumer/     # Email notification consumer
│       ├── monitoring/         # Prometheus + Grafana
│       └── evidently-ui/       # Evidently UI
├── event-consumer/              # Kafka consumer for email notifications
├── models/                      # YOLO model and conversion scripts
├── tests/
│   ├── performance/            # Load testing with Locust
│   ├── data_drift/             # YOLOv8 drift detection
│   └── ml-service/             # ML service integration tests
└── .github/workflows/          # CI/CD automation
```

## 🛠️ Quick Setup

This project includes two complete MLOps pipelines:
1. **Computer Vision Pipeline** (YOLOv8 with Triton) - See sections below
2. **Tabular ML Pipeline** (Iris with MLFlow + Airflow) - See [ml-pipeline/README.md](ml-pipeline/README.md)

### Prerequisites

- GCP account with billing enabled
- `gcloud`, `terraform`, `kubectl`, `helm` installed
- Python 3.10+
- Docker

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
# Edit env with your GCP project ID, region, bucket names:
# - gcs_bucket_name: For YOLO models
# - gcs_ml_data_bucket_name: For tabular ML data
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

#### A. Computer Vision Services (YOLOv8)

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
```

#### B. Tabular ML Services (Iris + MLFlow + Airflow)

```bash
# Deploy MLFlow
helm upgrade --install mlflow ./infrastructure/kubernetes/mlflow \
    --set gcs.bucketName=$GCS_ML_DATA_BUCKET_NAME

# Deploy Airflow
helm upgrade --install airflow ./infrastructure/kubernetes/airflow \
    --set gcs.bucketName=$GCS_ML_DATA_BUCKET_NAME \
    --set mlflow.trackingUri=http://mlflow:5000

# Build & deploy ML service
export ML_SERVICE_IMAGE="$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-service:$IMAGE_TAG"

docker build -t $ML_SERVICE_IMAGE ./ml-service
docker push $ML_SERVICE_IMAGE

helm upgrade --install ml-service ./infrastructure/kubernetes/ml-service \
    --set image.repository=$GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-service \
    --set image.tag=$IMAGE_TAG \
    --set mlflow.trackingUri=http://mlflow:5000
```

#### C. Monitoring & Observability

```bash
# Deploy Prometheus + Grafana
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
# YOLOv8 Backend API
kubectl port-forward svc/backend 8080:8080
curl -X POST -F "file=@test.jpg" http://localhost:8080/invocations

# ML Service (Iris)
kubectl port-forward svc/ml-service 8082:8080
curl http://localhost:8082/docs  # OpenAPI docs

# MLFlow UI
kubectl port-forward svc/mlflow 5000:5000
# Access at http://localhost:5000

# Airflow UI (default: admin/admin)
kubectl port-forward svc/airflow-webserver 8081:8080
# Access at http://localhost:8081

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

#### YOLOv8 Drift
```bash
cd tests/data_drift
pip install -r requirements.txt

# Set test image (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg
export BACKEND_URL=http://localhost:8000

python test_yolo_drift_real.py
```

#### Iris ML Service Tests
```bash
cd tests/ml-service
pip install -r requirements.txt

# Port-forward ML service first
kubectl port-forward svc/ml-service 8082:8080

# Run tests
pytest test_predictions.py -v
pytest test_drift_detection.py -v
```

## 🔄 CI/CD

GitHub Actions automatically builds and deploys on push to `main`. Configure these secrets:

- `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_ZONE`
- `GKE_CLUSTER_NAME`
- `GCS_BUCKET_NAME` (for YOLOv8 models)
- `GCS_ML_DATA_BUCKET_NAME` (for tabular ML data)
- `ARTIFACT_REGISTRY_REPO`, `BACKEND_IMAGE_NAME`
- `GCP_KEY_FILE` (entire service account JSON)
- `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_TO`, `EMAIL_FROM` (for Kafka email notifications)

See [.github/SETUP_SECRETS.md](.github/SETUP_SECRETS.md) for detailed setup instructions.

### Deployed Services

The CI/CD pipeline automatically deploys:
- **Triton Inference Server** (YOLOv8)
- **Backend** (YOLOv8 FastAPI service)
- **MLFlow** (Experiment tracking)
- **Airflow** (Workflow orchestration)
- **ML Service** (Iris classification service)
- **Kafka** (Event streaming)
- **Event Consumer** (Email notifications)
- **Evidently UI** (Drift visualization)
- **Monitoring** (Prometheus + Grafana)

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

## 📨 Event Streaming with Kafka

The system includes a complete event-driven architecture using Apache Kafka for real-time monitoring and notifications.

### Event Topics

1. **ml-predictions**: Every prediction request (high volume)
2. **drift-alerts**: Data/concept drift detected (low volume, critical)
3. **dag-events**: Airflow DAG success/failure (medium volume)
4. **training-events**: Model training completion (low volume)

### Event Producers

- **ML Service**: Sends prediction events and drift alerts
- **Airflow DAGs**: Sends DAG completion/failure and training events

### Event Consumers

- **Email Notification Consumer**: 
  - Subscribes to all topics
  - Sends formatted HTML emails for important events
  - Configurable per event type (predictions disabled by default)

### Email Configuration

Set up Gmail App Password for email notifications:

1. Go to https://myaccount.google.com/apppasswords
2. Generate an App Password
3. Add to GitHub secrets:
   - `SMTP_USERNAME`: Your Gmail address
   - `SMTP_PASSWORD`: The generated App Password
   - `EMAIL_TO`: Recipient email
   - `EMAIL_FROM`: Sender email (usually same as SMTP_USERNAME)

**Email Notifications Include:**
- 🔴 **Drift Alerts** (High Priority): When data drift exceeds threshold
- ✅ **DAG Success**: When Airflow DAGs complete successfully
- ❌ **DAG Failures**: When Airflow DAGs fail with error details
- 🎯 **Training Complete**: Model training metrics and promotion status
- 🔮 **Predictions** (Optional): Individual predictions (disabled by default)

### Monitoring Kafka

```bash
# Check Kafka pods
kubectl get pods | grep kafka

# View consumer logs
kubectl logs -f event-consumer-<pod-id>

# Check topic messages
kubectl exec -it kafka-<pod-id> -- kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic drift-alerts \
  --from-beginning
```

### Architecture Documentation

For detailed architecture, schemas, and extending the system, see:
[infrastructure/kubernetes/kafka/KAFKA_ARCHITECTURE.md](infrastructure/kubernetes/kafka/KAFKA_ARCHITECTURE.md)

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

## 🎓 ML Pipeline Deep Dive

For detailed information about the tabular ML pipeline, see:
- **[ml-pipeline/README.md](ml-pipeline/README.md)** - Complete pipeline documentation
- Training with MLFlow experiment tracking
- Model registry and promotion
- Airflow DAG workflows
- Drift monitoring and automated retraining
- API usage examples

### Quick Tabular ML Workflow

```bash
# 1. Generate training data
python ml-pipeline/data/generate_iris_data.py --output data/iris.csv

# 2. Train model with MLFlow tracking
python ml-pipeline/training/train_model.py \
  --data-path data/iris.csv \
  --mlflow-uri http://localhost:5000 \
  --experiment-name iris_classification \
  --promote

# 3. Make predictions
curl -X POST http://localhost:8082/predict \
  -H "Content-Type: application/json" \
  -d '{
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
  }'

# 4. Check drift and trigger retraining if needed
python ml-pipeline/monitoring/check_drift.py \
  --ml-service-url http://localhost:8082 \
  --airflow-url http://localhost:8081 \
  --trigger-retraining
```

## 📝 Notes

- **CPU-optimized**: Uses ONNX Runtime on CPU nodes (e2-standard-4)
- **Two GCS Buckets**: Separate buckets for YOLO models and ML data
- **Terraform state**: Should be stored remotely (S3, GCS) for production
- **Test images**: Set `TEST_IMAGE_PATH` env var or tests will use dummy images
- **Backend Port**: Backend service runs on port 8080 internally (use `kubectl port-forward svc/backend 8080:8080`)
- **ML Service requires model**: Train and register an Iris model in MLFlow first (see ml-pipeline/README.md)
- **GPU support**: Not configured by default, see `models/config.pbtxt` and Terraform to enable
- **Airflow DAGs**: Located in `infrastructure/kubernetes/airflow/dags/`
- **Model Versioning**: All models tracked in MLFlow registry with staging/production stages

## 📄 License

MIT
