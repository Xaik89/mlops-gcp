"""Quick training script for Iris model."""
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

# Load Iris dataset
print("="*50)
print("TRAINING IRIS MODEL")
print("="*50)
print("Loading Iris dataset...")
iris = load_iris()
X = iris.data
y = iris.target

# Split data
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
print(f"Training samples: {len(X_train)}, Test samples: {len(X_test)}")

# Set MLFlow tracking URI
mlflow.set_tracking_uri("http://localhost:5000")
mlflow.set_experiment("iris_classification")

# Train model
print("\nTraining Random Forest model...")
with mlflow.start_run(run_name="iris_rf_quick_training"):
    # Log parameters
    mlflow.log_param("model_type", "RandomForest")
    mlflow.log_param("n_estimators", 100)
    mlflow.log_param("max_depth", 10)
    mlflow.log_param("random_state", 42)
    
    # Train
    model = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    
    print(f"\n{'='*50}")
    print("MODEL EVALUATION")
    print("="*50)
    print(f"Accuracy: {accuracy:.4f}")
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, target_names=iris.target_names))
    
    # Log metrics
    mlflow.log_metric("accuracy", accuracy)
    mlflow.log_metric("test_samples", len(y_test))
    
    # Register model
    print("\nRegistering model in MLFlow...")
    mlflow.sklearn.log_model(model, "model", registered_model_name="iris_classifier")
    
    run_id = mlflow.active_run().info.run_id
    print(f"Run ID: {run_id}")

# Promote to Production
print("\n" + "="*50)
print("PROMOTING MODEL TO PRODUCTION")
print("="*50)
client = MlflowClient()
model_name = "iris_classifier"

# Get latest version
versions = client.search_model_versions(f"name='{model_name}'")
if versions:
    latest_version = sorted(versions, key=lambda x: int(x.version), reverse=True)[0]
    print(f"Latest version: {latest_version.version}")
    
    # Transition to Production
    client.transition_model_version_stage(
        name=model_name,
        version=latest_version.version,
        stage="Production",
        archive_existing_versions=True
    )
    print(f"✅ Model version {latest_version.version} promoted to Production!")
else:
    print("❌ No model versions found")

print("\n" + "="*50)
print("TRAINING COMPLETE!")
print("="*50)
print(f"Model: {model_name}")
print(f"MLFlow URI: http://localhost:5000")
print("Next: Scale up ML Service to use the model")

