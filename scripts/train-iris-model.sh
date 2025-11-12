#!/bin/bash
# Quick training script for Iris model
# Trains model in Kubernetes and registers in MLFlow

set -e

echo "🚀 Training Iris model in Kubernetes cluster..."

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

echo ""
echo "✅ Training complete! Scaling up ML Service..."
kubectl scale deployment ml-service --replicas=1

echo "⏳ Waiting for ML Service to be ready..."
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=ml-service --timeout=60s

echo ""
echo "🎉 Success! ML Service is ready with trained model."
echo ""
echo "Test prediction:"
echo "  kubectl port-forward svc/ml-service 8082:8080 &"
echo "  curl -X POST http://localhost:8082/predict \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"sepal_length\":5.1,\"sepal_width\":3.5,\"petal_length\":1.4,\"petal_width\":0.2}'"

