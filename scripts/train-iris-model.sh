#!/usr/bin/env bash
# Optional in-cluster demo. Use one promotion writer at a time.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"

# Stream the same gate used by Airflow into the transient trainer.
{
  cat "$root/ml-pipeline/training/promotion.py"
  cat <<'PYTHON'
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

X, y = load_iris(return_X_y=True)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)
mlflow.set_tracking_uri("http://mlflow:5000")
mlflow.set_experiment("iris_classification")
with mlflow.start_run(run_name="iris_rf_lab") as run:
    model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
    model.fit(X_train, y_train)
    mlflow.log_param("holdout_sha256", holdout_id(X_test, y_test))
    mlflow.log_metric("accuracy", accuracy_score(y_test, model.predict(X_test)))
    mlflow.sklearn.log_model(model, "model")
    run_id = run.info.run_id
    version = mlflow.register_model(f"runs:/{run_id}/model", "iris_classifier").version

client = MlflowClient()
decision = evaluate_candidate(client, "iris_classifier", version, run_id)
print(decision)
if not promote_best_model(client, decision):
    raise SystemExit("Candidate rejected. No scaling requested.")
PYTHON
} | kubectl run python-trainer --rm -i --restart=Never --image=python:3.10-slim \
    --command -- bash -ec 'pip install --quiet scikit-learn==1.3.2 mlflow==2.9.2 pandas==2.0.3 numpy==1.24.3 google-cloud-storage==2.10.0 "setuptools<81" </dev/null && python3 -'

kubectl scale deployment ml-service --replicas=1
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=ml-service --timeout=60s
echo "If the service was already running, POST /model/reload and check /model-info."
