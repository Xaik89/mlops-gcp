# Tabular ML Pipeline (Iris Classification)

This directory contains a complete MLOps pipeline for tabular data classification using the Iris dataset. The pipeline demonstrates the full ML lifecycle: data ingestion, preprocessing, training, deployment, monitoring, and automated retraining.

## Architecture Overview

```
┌─────────────────┐
│  Data Sources   │ (Iris dataset with synthetic variations)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    Airflow      │ (Data ingestion & orchestration)
│  Data Ingestion │
│      DAG        │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   GCS Bucket    │ (Raw data storage)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Training      │ (sklearn Random Forest + MLFlow)
│   Pipeline      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    MLFlow       │ (Experiment tracking & model registry)
│   Registry      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   ML Service    │ (FastAPI serving with model loading)
│   (FastAPI)     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Evidently     │ (Drift monitoring)
│  Drift Monitor  │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    Airflow      │ (Automated retraining)
│  Retraining DAG │
└─────────────────┘
```

## Directory Structure

```
ml-pipeline/
├── data/
│   ├── generate_iris_data.py    # Generate synthetic Iris data
│   └── upload_to_gcs.py          # GCS upload utility
├── training/
│   ├── train_model.py            # Main training script with MLFlow
│   ├── preprocess.py             # Data preprocessing
│   └── evaluate.py               # Model evaluation metrics
├── deployment/
│   ├── promote_model.py          # Model promotion to Production
│   └── deploy_to_service.py      # Trigger service reload
├── monitoring/
│   ├── drift_analyzer.py         # Evidently drift analysis
│   └── check_drift.py            # Check drift & trigger retraining
└── requirements.txt              # Python dependencies
```

## Quick Start

### 1. Generate Data

```bash
# Generate standard Iris dataset
python ml-pipeline/data/generate_iris_data.py \
  --output data/iris_data.csv \
  --samples 150 \
  --seed 42

# Generate time series with drift
python ml-pipeline/data/generate_iris_data.py \
  --output data/iris_time_series.csv \
  --time-series \
  --days 30 \
  --samples-per-day 10 \
  --drift-start-day 20
```

### 2. Upload to GCS

```bash
# Upload to GCS bucket
python ml-pipeline/data/upload_to_gcs.py upload \
  --local-path data/iris_data.csv \
  --bucket your-ml-data-bucket \
  --gcs-path data/iris/iris_data.csv
```

### 3. Train Model

```bash
# Train Random Forest with MLFlow tracking
python ml-pipeline/training/train_model.py \
  --data-path data/iris_data.csv \
  --mlflow-uri http://localhost:5000 \
  --experiment-name iris_classification \
  --model-type random_forest \
  --promote

# Compare multiple models
python ml-pipeline/training/train_model.py \
  --data-path data/iris_data.csv \
  --mlflow-uri http://localhost:5000 \
  --experiment-name iris_classification \
  --model-type compare_all
```

### 4. Promote Model to Production

```bash
# Supply the exact version and matching run printed by the trainer.
python ml-pipeline/deployment/promote_model.py \
  --model-name iris_classifier \
  --version "$MODEL_VERSION" \
  --run-id "$RUN_ID" \
  --stage Production \
  --mlflow-uri http://localhost:5000
```

### 5. Deploy to ML Service

```bash
# Trigger ML service to reload model
python ml-pipeline/deployment/deploy_to_service.py \
  --service-url http://localhost:8082 \
  --wait

# Port-forward ML service first if in Kubernetes
kubectl port-forward svc/ml-service 8082:8080
```

### 6. Monitor Drift

```bash
# Analyze drift between reference and current data
python ml-pipeline/monitoring/drift_analyzer.py \
  --reference-data data/reference_data.csv \
  --current-data data/current_data.csv \
  --output-report drift_report.html \
  --analyze-concept-drift

# Check drift from ML service and trigger retraining
python ml-pipeline/monitoring/check_drift.py \
  --ml-service-url http://localhost:8082 \
  --airflow-url http://localhost:8081 \
  --data-drift-threshold 0.1 \
  --trigger-retraining \
  --output-json drift_check_results.json
```

## Training Pipeline

### Features

- **Multiple Model Types**: Random Forest, Decision Tree, Logistic Regression
- **Hyperparameter Tuning**: Grid search with cross-validation
- **MLFlow Integration**: Automatic experiment tracking, parameter logging, metric logging
- **Model Registry**: Automatic registration in MLFlow model registry
- **Model Comparison**: Compare multiple models and select best
- **Feature Importance**: Log feature importances for Random Forest
- **Artifacts**: Save confusion matrix plots and other visualizations

### Training Metrics Logged

- Accuracy, Precision, Recall, F1 Score (macro and weighted)
- Per-class metrics for each Iris species
- ROC AUC (one-vs-rest)
- Confusion matrix
- Feature importances
- Cross-validation scores

### Example Training Output

```
==================================================
TRAINING RANDOM FOREST CLASSIFIER
==================================================
Performing grid search with cross-validation...
Best parameters: {'max_depth': 10, 'n_estimators': 100, ...}
Best CV score: 0.9600

==================================================
MODEL EVALUATION REPORT
==================================================
Overall Metrics:
  Accuracy:           0.9667
  Precision (macro):  0.9722
  Recall (macro):     0.9667
  F1 Score (macro):   0.9681
  ROC AUC (OvR):      0.9944

Per-Class Metrics:
  Setosa:
    Precision: 1.0000
    Recall:    1.0000
    F1 Score:  1.0000
  Versicolor:
    Precision: 0.9333
    Recall:    0.9333
    F1 Score:  0.9333
  Virginica:
    Precision: 0.9833
    Recall:    0.9667
    F1 Score:  0.9750
```

## Deployment

### Model Promotion

Models go through stages in MLFlow registry:
1. **None**: Newly trained model
2. **Staging**: Model under evaluation
3. **Production**: Current serving model
4. **Archived**: Old models

### Automatic Promotion

The [shared promotion gate](training/promotion.py) requires the exact MLflow version and run ID. The first model must reach 80% accuracy. Subsequent models must improve by more than one percentage point on an identical holdout. Use one writer at a time. See the [lab constraints](../README.md#can-a-different-model-slip-through-after-evaluation).

## Monitoring & Drift Detection

### Data Drift

Monitors changes in input feature distributions:
- Tracks 4 Iris features: sepal length/width, petal length/width
- Uses Evidently's statistical tests
- Generates drift score (0-1)
- Identifies which specific features have drifted

### Concept Drift

Monitors changes in target variable distribution:
- Tracks changes in class proportions (setosa/versicolor/virginica)
- Detects significant shifts (> 20% change threshold)

### Prediction Drift

Monitors changes in model predictions:
- Tracks changes in predicted class distribution
- Helps identify model performance degradation

### Drift Thresholds

Default thresholds for triggering retraining:
- Data drift score > 0.1 (10% of features drifted)
- Concept drift detected (>20% class distribution shift)
- More than 2 features drifted

### Evidently Reports

Generate comprehensive HTML reports:

```python
from ml_pipeline.monitoring.drift_analyzer import IrisDriftAnalyzer

analyzer = IrisDriftAnalyzer(reference_df)
analyzer.generate_html_report(current_df, "drift_report.html")
```

## Airflow DAGs

### Data Ingestion DAG (`iris_data_ingestion`)

**Schedule**: Daily

**Tasks**:
1. `generate_data`: Generate synthetic Iris batch
2. `validate_data`: Validate data quality
3. `upload_to_gcs`: Upload to GCS bucket
4. `log_statistics`: Log data statistics

### Retraining DAG (`iris_model_retraining`)

**Schedule**: Daily

**Tasks**:
1. `check_drift`: Check drift metrics from ML service
2. `decide_retraining`: Evaluate if retraining needed
3. `trigger_training`: Start training pipeline
4. `evaluate_model`: Evaluate new model
5. `decide_promotion`: Compare with production model
6. `promote_model`: Promote if better

## Integration with Kubernetes

All components are deployed in Kubernetes:

### Port Forwarding for Local Access

```bash
# MLFlow UI
kubectl port-forward svc/mlflow 5000:5000

# Airflow UI
kubectl port-forward svc/airflow-webserver 8081:8080

# ML Service
kubectl port-forward svc/ml-service 8082:8080

# Access UIs:
# - MLFlow: http://localhost:5000
# - Airflow: http://localhost:8081 (admin/admin)
# - ML Service: http://localhost:8082/docs
```

### View Logs

```bash
# ML Service logs
kubectl logs -f deployment/ml-service

# Airflow scheduler logs
kubectl logs -f deployment/airflow-scheduler

# MLFlow logs
kubectl logs -f deployment/mlflow
```

## API Usage

### Make Predictions

```python
import requests

# Single prediction
features = {
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
}

response = requests.post(
    "http://localhost:8082/predict",
    json=features
)

print(response.json())
# {
#   "predicted_class": 0,
#   "predicted_class_name": "setosa",
#   "probabilities": {
#     "setosa": 1.0,
#     "versicolor": 0.0,
#     "virginica": 0.0
#   },
#   "model_version": "1"
# }

# Batch prediction
batch_request = {
    "instances": [features, features]
}

response = requests.post(
    "http://localhost:8082/predict/batch",
    json=batch_request
)
```

### Check Model Info

```python
response = requests.get("http://localhost:8082/model-info")
print(response.json())
# {
#   "loaded": true,
#   "model_name": "iris_classifier",
#   "model_version": "1",
#   "model_stage": "Production",
#   "mlflow_uri": "http://mlflow:5000"
# }
```

### Check Drift Stats

```python
response = requests.get("http://localhost:8082/drift/stats")
print(response.json())
# {
#   "status": "success",
#   "data_drift_score": 0.25,
#   "n_drifted_features": 1,
#   "n_features": 4,
#   "concept_drift": false,
#   "current_samples": 100,
#   "reference_samples": 150
# }
```

## Troubleshooting

### Model Not Loading

```bash
# Check MLFlow is accessible
curl http://localhost:5000/health

# Check if model exists in registry
mlflow models list --name iris_classifier

# View ML service logs
kubectl logs deployment/ml-service
```

### Airflow DAG Not Running

```bash
# Check Airflow scheduler
kubectl logs deployment/airflow-scheduler

# Check DAG in UI
# Go to http://localhost:8081 and toggle DAG on
```

### Drift Not Detected

```bash
# Set reference data first
curl -X POST http://localhost:8082/drift/reference

# Send enough predictions (need 30+ samples)
# Then check stats
curl http://localhost:8082/drift/stats
```

## Best Practices

1. **Version Control**: Track all training scripts, configurations, and DAGs in Git
2. **Experiment Tracking**: Always log experiments to MLFlow with descriptive names
3. **Model Validation**: Thoroughly validate models before promotion
4. **Monitoring**: Set up alerts for drift detection thresholds
5. **Retraining**: Balance automated retraining with manual review
6. **Data Quality**: Implement comprehensive validation checks
7. **Testing**: Run integration tests before deploying to production

## Next Steps

1. Add more sophisticated feature engineering
2. Implement A/B testing for model comparison
3. Add model explainability (SHAP, LIME)
4. Implement online learning capabilities
5. Add alerting via Slack/email for drift detection
6. Implement canary deployments for model updates
7. Add data lineage tracking
8. Implement model performance monitoring dashboard

