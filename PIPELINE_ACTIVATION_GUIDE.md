# ML Pipeline Activation Guide

This guide shows you how to activate and run the complete ML pipeline in your Kubernetes/Airflow environment.

## 🎯 Complete Pipeline Flow

```
1. iris_data_ingestion DAG
   ├─ Generate synthetic Iris data
   ├─ Validate data quality
   ├─ Upload to GCS
   └─ Log statistics
              ↓
2. iris_model_retraining DAG
   ├─ Check if production model exists
   ├─ Check for data drift (if model exists)
   ├─ Decide: Initial training OR Retraining OR Skip
   ├─ Train model (using ml-pipeline/training code)
   ├─ Evaluate and compare with production
   ├─ Promote to Production (if better or first model)
   └─ Notify ML service to reload
```

**Key Point:** The `iris_model_retraining` DAG handles **BOTH** initial training AND retraining using your existing `ml-pipeline/training` code.

## 🎯 Quick Start (3 Steps)

### Step 1: Verify Services Are Running

```bash
# Check all services are running
make check-dashboards

# Port-forward Airflow UI
make port-forward-airflow
# Or manually:
kubectl port-forward svc/airflow-webserver 8081:8080
```

Access Airflow UI at: **http://localhost:8081** (admin/admin)

### Step 2: Make ml-pipeline Code Available to Airflow

The training DAG uses your existing `ml-pipeline/training` code (no duplication!). You need to make it accessible to Airflow.

**Option A: Mount ml-pipeline as Volume (Recommended for Development)**

Update `infrastructure/kubernetes/airflow/values.yaml` or use Helm values:

```yaml
# Add volume mount for ml-pipeline
extraVolumes:
  - name: ml-pipeline
    hostPath:
      path: /path/to/mlops-ex/ml-pipeline  # Adjust path
      type: Directory

extraVolumeMounts:
  - name: ml-pipeline
    mountPath: /opt/airflow/ml-pipeline
    readOnly: true
```

Then upgrade Airflow:
```bash
helm upgrade airflow ./infrastructure/kubernetes/airflow \
    --set gcs.bucketName=YOUR_ML_DATA_BUCKET_NAME \
    --set mlflow.trackingUri=http://mlflow:5000
```

**Option B: Copy ml-pipeline into Airflow Container (Quick Test)**

```bash
# Get Airflow pod name
AIRFLOW_POD=$(kubectl get pods | grep airflow-scheduler | awk '{print $1}')

# Copy ml-pipeline code into the pod
kubectl cp ml-pipeline $AIRFLOW_POD:/opt/airflow/ml-pipeline

# Install dependencies
kubectl exec -it $AIRFLOW_POD -- pip install -r ml-pipeline/requirements.txt
```

**Option C: Use KubernetesPodOperator DAG Instead**

If mounting is difficult, use `iris_training_k8s` DAG which runs training in a separate pod with the ml-pipeline Docker image.

### Step 3: Configure Airflow Environment Variables

Make sure Airflow has the correct GCS bucket name configured:

```bash
# Check current Airflow configuration
kubectl get configmap airflow-config -o yaml | grep GCS

# If GCS_ML_DATA_BUCKET_NAME is not set, update Airflow Helm values
# Edit infrastructure/kubernetes/airflow/values.yaml:
#   gcs:
#     bucketName: "your-ml-data-bucket-name"

# Then upgrade Airflow:
helm upgrade airflow ./infrastructure/kubernetes/airflow \
    --set gcs.bucketName=YOUR_ML_DATA_BUCKET_NAME \
    --set mlflow.trackingUri=http://mlflow:5000
```

### Step 4: Trigger the Pipeline

Go to Airflow UI (http://localhost:8081) and trigger these DAGs:

1. **`iris_data_ingestion`** (Optional) - Generates data and uploads to GCS
   - Can skip if you want to use default sklearn Iris dataset
2. **`iris_model_retraining`** - Trains model and registers to MLFlow
   - Handles BOTH initial training and retraining
   - Uses your real `ml-pipeline/training` code

---

## 📋 Detailed Steps

### Step 1: Generate Data and Upload to GCS

**DAG:** `iris_data_ingestion`

**What it does:**
- Generates 50 samples of Iris data with synthetic variations
- Validates data quality
- Uploads to GCS bucket at `data/iris/raw/YYYY/MM/DD/iris_batch_YYYYMMDD.csv`
- Logs statistics

**How to trigger:**

1. Open Airflow UI: http://localhost:8081
2. Find DAG `iris_data_ingestion`
3. Toggle it ON (if paused)
4. Click "Trigger DAG" (play button)
5. Click on the DAG name to see progress
6. Wait for all tasks to complete (green)

**Expected output:**
- Task `generate_data`: ✅ Success
- Task `validate_data`: ✅ Success  
- Task `upload_to_gcs`: ✅ Success
- Task `log_statistics`: ✅ Success

**Verify data in GCS:**
```bash
# List uploaded files
gsutil ls gs://YOUR_ML_DATA_BUCKET_NAME/data/iris/raw/

# View a file
gsutil cat gs://YOUR_ML_DATA_BUCKET_NAME/data/iris/raw/2024/01/01/iris_batch_20240101.csv | head
```

---

### Step 2: Train Model and Register to MLFlow

**DAG:** `iris_model_retraining`

**What it does:**
1. **Check for production model** - Determines if this is initial training or retraining
2. **Check drift** (if model exists) - Queries ML service for drift metrics
3. **Decide training** - Triggers training if:
   - No production model exists (initial training), OR
   - Data drift > 10% threshold, OR
   - Concept drift detected
4. **Train model** - Uses your real `ml-pipeline/training/train_model.py` code
   - Calls `train_random_forest()` function
   - Uses `preprocess_data()`, `validate_data_quality()` functions
   - Logs to MLFlow experiment
5. **Evaluate model** - Compares new model with current production model
6. **Promote** - Promotes to Production if:
   - No production model exists (always promote first model), OR
   - New model accuracy > current + 1% improvement threshold
7. **Notify ML service** - Triggers model reload

**How to trigger:**

1. Open Airflow UI: http://localhost:8081
2. Find DAG `iris_model_retraining`
3. Toggle it ON (if paused)
4. Click "Trigger DAG"
5. Monitor progress

**Expected output for initial training:**
- Task `check_drift`: ✅ Success
  - Logs: "No production model exists - initial training will be triggered"
- Task `decide_retraining`: ✅ Success → branches to `trigger_training`
- Task `trigger_training`: ✅ Success
  - Logs: "TRAINING MODEL USING ml-pipeline/training/train_model.py"
  - Logs: "TRAINING COMPLETED SUCCESSFULLY"
- Task `evaluate_model`: ✅ Success
  - Logs: "No production model exists - this will be the first model"
- Task `decide_promotion`: ✅ Success → branches to `promote_model`
- Task `promote_model`: ✅ Success
  - Logs: "✅ Model successfully promoted to Production in MLFlow"
  - Logs: "✅ ML service notified to reload model"

**Verify in MLFlow:**

```bash
# Port-forward MLFlow UI
make port-forward-mlflow
# Or manually:
kubectl port-forward svc/mlflow 5000:5000
```

Open: **http://localhost:5000**

You should see:
- Experiment: `iris_classification`
- Run with model logged
- Model registry: `iris_classifier` with version 1 in Production stage

---

## 🔧 Understanding the DAGs

### iris_model_retraining (Main Pipeline - Use This!)

This is the **main pipeline DAG** that handles everything:
- ✅ Initial training (when no model exists)
- ✅ Automated retraining (when drift detected)
- ✅ Uses your real `ml-pipeline/training` code
- ✅ Handles model comparison and promotion
- ✅ Notifies ML service

**When it runs:**
- Scheduled: Daily (checks for drift)
- Manual: Trigger anytime for initial training or retraining

### iris_data_ingestion (Data Generation)

Generates and uploads synthetic Iris data to GCS. Optional - the training DAG can use default sklearn dataset if no GCS data exists.

### iris_training (Standalone - Optional)

A simpler standalone training DAG. Not needed if you use `iris_model_retraining`.

### iris_training_k8s (KubernetesPodOperator Alternative)

If you prefer to use the KubernetesPodOperator version, you need to:

### Build and Push Training Docker Image

```bash
# Set your environment variables
source env

# Build training image
cd ml-pipeline
docker build -t $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-training:latest .

# Push to Artifact Registry
gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
docker push $GCP_REGION-docker.pkg.dev/$GCP_PROJECT_ID/$ARTIFACT_REGISTRY_REPO/ml-training:latest

# Update the DAG with your image path
# Edit infrastructure/kubernetes/airflow/dags/iris_training_dag_k8s.py
# Change line 50 to your image path
```

Then trigger `iris_training_k8s` DAG instead.

---

## 🐛 Troubleshooting

### Issue: DAG Not Appearing in Airflow UI

**Solution:**
```bash
# Check if DAGs are loaded
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
    airflow dags list

# Check for import errors
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
    airflow dags list-import-errors

# Restart Airflow scheduler
kubectl rollout restart deployment airflow-scheduler
```

### Issue: GCS Upload Fails

**Solution:**
```bash
# Check if GCS credentials are available
kubectl get secret gcs-sa-key

# If missing, create it:
kubectl create secret generic gcs-sa-key \
    --from-file=gcp-credentials.json=service-account-key.json

# Check if bucket name is set
kubectl get configmap airflow-config -o yaml | grep GCS
```

### Issue: Training Fails - MLFlow Connection Error

**Solution:**
```bash
# Check MLFlow is running
kubectl get pods | grep mlflow

# Check MLFlow service
kubectl get svc mlflow

# Test connection from Airflow pod
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
    curl http://mlflow:5000/health
```

### Issue: Training Fails - Cannot Find ml-pipeline Code

**Solution:**

The DAG tries to find ml-pipeline in these locations:
- `/app/ml-pipeline`
- `/opt/airflow/ml-pipeline`
- `/tmp/ml-pipeline`
- `/workspace/ml-pipeline`

**Option 1: Mount ml-pipeline as volume (see Step 2 above)**

**Option 2: Copy code into Airflow pod:**
```bash
AIRFLOW_POD=$(kubectl get pods | grep airflow-scheduler | awk '{print $1}')
kubectl cp ml-pipeline $AIRFLOW_POD:/opt/airflow/ml-pipeline
```

**Option 3: Check if ml-pipeline exists:**
```bash
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
    ls -la /opt/airflow/ml-pipeline
```

### Issue: Training Fails - Missing Dependencies

**Solution:**

The training code requires dependencies from `ml-pipeline/requirements.txt`. Install them:

```bash
AIRFLOW_POD=$(kubectl get pods | grep airflow-scheduler | awk '{print $1}')

# Install ml-pipeline dependencies
kubectl exec -it $AIRFLOW_POD -- pip install -r /opt/airflow/ml-pipeline/requirements.txt

# Or install manually:
kubectl exec -it $AIRFLOW_POD -- pip install mlflow scikit-learn pandas google-cloud-storage
```

For production, build a custom Airflow image with these dependencies or use KubernetesPodOperator.

### Issue: Model Not Promoting to Production

**Solution:**
```bash
# Check MLFlow model registry
# Port-forward MLFlow and check UI

# Manually promote via MLFlow UI:
# 1. Go to http://localhost:5000
# 2. Navigate to Models → iris_classifier
# 3. Click on version
# 4. Click "Transition to" → Production
```

---

## 📊 Verify Complete Pipeline

After running both DAGs, verify everything worked:

### 1. Check Data in GCS
```bash
gsutil ls -r gs://YOUR_ML_DATA_BUCKET_NAME/data/iris/
```

### 2. Check MLFlow Experiments
```bash
# Port-forward MLFlow
kubectl port-forward svc/mlflow 5000:5000

# Open http://localhost:5000
# Should see experiment "iris_classification" with runs
```

### 3. Check Model Registry
```bash
# In MLFlow UI, go to Models tab
# Should see "iris_classifier" with version 1 in Production
```

### 4. Check ML Service Can Load Model
```bash
# Port-forward ML service
kubectl port-forward svc/ml-service 8082:8080

# Check model info
curl http://localhost:8082/model-info

# Should show:
# {
#   "loaded": true,
#   "model_name": "iris_classifier",
#   "model_version": "1",
#   "model_stage": "Production"
# }
```

---

## 🔄 Complete Workflow Summary

```
┌──────────────────────────────────────────────────────────────┐
│ 1. iris_data_ingestion DAG (Optional)                       │
│    ├─ generate_data: Generate 50 Iris samples               │
│    ├─ validate_data: Validate quality                       │
│    ├─ upload_to_gcs: Upload to GCS                          │
│    └─ log_statistics: Log stats                             │
└──────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────┐
│ 2. iris_model_retraining DAG (Main Pipeline)                │
│    ├─ check_drift:                                          │
│    │  ├─ Check if production model exists                  │
│    │  └─ Check drift metrics (if model exists)             │
│    ├─ decide_retraining:                                    │
│    │  ├─ Initial training (no model)                       │
│    │  ├─ Retraining (drift detected)                       │
│    │  └─ Skip (no drift)                                   │
│    ├─ trigger_training:                                     │
│    │  ├─ Load data using ml-pipeline/training/preprocess   │
│    │  ├─ Train using ml-pipeline/training/train_model      │
│    │  └─ Log to MLFlow                                     │
│    ├─ evaluate_model:                                       │
│    │  └─ Compare with production model                     │
│    ├─ decide_promotion:                                     │
│    │  ├─ Always promote if first model                     │
│    │  └─ Promote if improvement > 1%                       │
│    └─ promote_model:                                        │
│       ├─ Use ml-pipeline/training/promote_best_model       │
│       ├─ Send Kafka event                                  │
│       └─ Notify ML service                                 │
└──────────────────────────────────────────────────────────────┘
                            ↓
┌──────────────────────────────────────────────────────────────┐
│ 3. ML Service automatically loads Production model           │
│    (receives reload notification from promote_model task)    │
└──────────────────────────────────────────────────────────────┘
```

**Key: This pipeline uses your real ml-pipeline/training code - no duplication!**

---

## 🎯 Next Steps

After successfully running the pipeline:

1. **Monitor in Grafana**: Check ML pipeline dashboard for metrics
2. **Test Predictions**: Make predictions via ML service API
3. **Monitor Drift**: Use `iris_model_retraining` DAG for automated retraining
4. **View in Evidently**: Check drift reports in Evidently UI

---

## 📚 Related Documentation

- [Dashboard Quick Start](DASHBOARD_QUICK_START.md) - Access all dashboards
- [ML Pipeline README](ml-pipeline/README.md) - Detailed pipeline documentation
- [Troubleshooting Guide](TROUBLESHOOTING.md) - Common issues and solutions
- [Main README](README.md) - Complete system documentation

---

**Happy training! 🚀**

