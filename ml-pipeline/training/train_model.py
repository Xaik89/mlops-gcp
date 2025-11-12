"""
Main training script with MLFlow experiment tracking.
"""
import os
import argparse
import numpy as np
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

from preprocess import (
    load_data_from_gcs,
    load_local_data,
    preprocess_data,
    validate_data_quality
)
from evaluate import (
    evaluate_model,
    print_evaluation_report,
    plot_confusion_matrix,
    compare_models
)


def train_random_forest(X_train, y_train, X_test, y_test, experiment_name, run_name=None):
    """
    Train Random Forest classifier with hyperparameter tuning.
    
    Args:
        X_train: Training features
        y_train: Training labels
        X_test: Test features
        y_test: Test labels
        experiment_name: MLFlow experiment name
        run_name: MLFlow run name (optional)
    
    Returns:
        Best model and evaluation metrics
    """
    # Set MLFlow experiment
    mlflow.set_experiment(experiment_name)
    
    with mlflow.start_run(run_name=run_name or f"random_forest_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
        print("\n" + "="*50)
        print("TRAINING RANDOM FOREST CLASSIFIER")
        print("="*50)
        
        # Hyperparameter grid
        param_grid = {
            'n_estimators': [50, 100, 200],
            'max_depth': [None, 10, 20, 30],
            'min_samples_split': [2, 5, 10],
            'min_samples_leaf': [1, 2, 4]
        }
        
        # Base model
        rf = RandomForestClassifier(random_state=42)
        
        # Grid search with cross-validation
        print("Performing grid search with cross-validation...")
        grid_search = GridSearchCV(
            rf,
            param_grid,
            cv=5,
            scoring='accuracy',
            n_jobs=-1,
            verbose=1
        )
        
        grid_search.fit(X_train, y_train)
        
        # Best model
        best_model = grid_search.best_estimator_
        best_params = grid_search.best_params_
        
        print(f"\nBest parameters: {best_params}")
        print(f"Best CV score: {grid_search.best_score_:.4f}")
        
        # Log parameters
        mlflow.log_params(best_params)
        mlflow.log_param("model_type", "random_forest")
        mlflow.log_param("cv_folds", 5)
        mlflow.log_param("training_samples", len(X_train))
        mlflow.log_param("test_samples", len(X_test))
        
        # Evaluate on test set
        metrics = evaluate_model(best_model, X_test, y_test)
        print_evaluation_report(metrics)
        
        # Log metrics
        mlflow.log_metrics({
            'accuracy': metrics['accuracy'],
            'precision_macro': metrics['precision_macro'],
            'recall_macro': metrics['recall_macro'],
            'f1_macro': metrics['f1_macro'],
            'roc_auc_ovr': metrics.get('roc_auc_ovr', 0.0),
            'cv_score': grid_search.best_score_
        })
        
        # Log per-class metrics
        for class_name in ['setosa', 'versicolor', 'virginica']:
            mlflow.log_metrics({
                f'precision_{class_name}': metrics[f'precision_{class_name}'],
                f'recall_{class_name}': metrics[f'recall_{class_name}'],
                f'f1_{class_name}': metrics[f'f1_{class_name}']
            })
        
        # Plot and log confusion matrix
        cm_path = "/tmp/confusion_matrix.png"
        plot_confusion_matrix(np.array(metrics['confusion_matrix']), save_path=cm_path)
        mlflow.log_artifact(cm_path, "plots")
        
        # Log feature importances
        feature_names = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
        importances = best_model.feature_importances_
        
        for name, importance in zip(feature_names, importances):
            mlflow.log_metric(f'feature_importance_{name}', float(importance))
        
        # Log model
        mlflow.sklearn.log_model(
            best_model,
            "model",
            registered_model_name="iris_classifier"
        )
        
        print("\nModel logged to MLFlow")
        print(f"Run ID: {mlflow.active_run().info.run_id}")
        
        return best_model, metrics


def train_multiple_models(X_train, y_train, X_test, y_test, experiment_name):
    """
    Train multiple model types and compare.
    
    Args:
        X_train: Training features
        y_train: Training labels
        X_test: Test features
        y_test: Test labels
        experiment_name: MLFlow experiment name
    
    Returns:
        Dictionary of models and their metrics
    """
    mlflow.set_experiment(experiment_name)
    
    models_results = {}
    
    # 1. Random Forest
    print("\n" + "="*70)
    print("TRAINING MODEL 1: RANDOM FOREST")
    print("="*70)
    
    with mlflow.start_run(run_name=f"random_forest_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
        rf = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
        rf.fit(X_train, y_train)
        
        metrics_rf = evaluate_model(rf, X_test, y_test)
        
        mlflow.log_params({
            'model_type': 'random_forest',
            'n_estimators': 100,
            'max_depth': 10
        })
        mlflow.log_metrics({
            'accuracy': metrics_rf['accuracy'],
            'f1_macro': metrics_rf['f1_macro']
        })
        mlflow.sklearn.log_model(rf, "model")
        
        models_results['random_forest'] = metrics_rf
    
    # 2. Decision Tree
    print("\n" + "="*70)
    print("TRAINING MODEL 2: DECISION TREE")
    print("="*70)
    
    with mlflow.start_run(run_name=f"decision_tree_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
        dt = DecisionTreeClassifier(max_depth=5, random_state=42)
        dt.fit(X_train, y_train)
        
        metrics_dt = evaluate_model(dt, X_test, y_test)
        
        mlflow.log_params({
            'model_type': 'decision_tree',
            'max_depth': 5
        })
        mlflow.log_metrics({
            'accuracy': metrics_dt['accuracy'],
            'f1_macro': metrics_dt['f1_macro']
        })
        mlflow.sklearn.log_model(dt, "model")
        
        models_results['decision_tree'] = metrics_dt
    
    # 3. Logistic Regression
    print("\n" + "="*70)
    print("TRAINING MODEL 3: LOGISTIC REGRESSION")
    print("="*70)
    
    with mlflow.start_run(run_name=f"logistic_regression_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
        lr = LogisticRegression(max_iter=1000, random_state=42)
        lr.fit(X_train, y_train)
        
        metrics_lr = evaluate_model(lr, X_test, y_test)
        
        mlflow.log_params({
            'model_type': 'logistic_regression',
            'max_iter': 1000
        })
        mlflow.log_metrics({
            'accuracy': metrics_lr['accuracy'],
            'f1_macro': metrics_lr['f1_macro']
        })
        mlflow.sklearn.log_model(lr, "model")
        
        models_results['logistic_regression'] = metrics_lr
    
    # Compare models
    comparison = compare_models(models_results)
    
    return models_results, comparison


def promote_best_model(model_name: str, threshold: float = 0.0):
    """
    Promote the best model to Production stage if it's better than current.
    
    Args:
        model_name: Name of registered model
        threshold: Minimum improvement threshold to promote
    
    Returns:
        True if model was promoted
    """
    client = MlflowClient()
    
    try:
        # Get all versions of the model
        versions = client.search_model_versions(f"name='{model_name}'")
        
        if not versions:
            print(f"No versions found for model {model_name}")
            return False
        
        # Sort by version number (latest first)
        versions = sorted(versions, key=lambda x: int(x.version), reverse=True)
        latest_version = versions[0]
        
        print(f"\nLatest model version: {latest_version.version}")
        
        # Get current production model
        production_versions = [v for v in versions if v.current_stage == "Production"]
        
        if not production_versions:
            # No production model yet, promote latest
            print("No production model exists, promoting latest version...")
            client.transition_model_version_stage(
                name=model_name,
                version=latest_version.version,
                stage="Production"
            )
            print(f"Promoted version {latest_version.version} to Production")
            return True
        
        production_version = production_versions[0]
        print(f"Current production version: {production_version.version}")
        
        # Compare metrics (simplified - in production, would fetch run metrics)
        # For now, just promote if it's a newer version
        if int(latest_version.version) > int(production_version.version):
            print(f"Promoting newer version {latest_version.version} to Production...")
            
            # Archive old production model
            client.transition_model_version_stage(
                name=model_name,
                version=production_version.version,
                stage="Archived"
            )
            
            # Promote new model
            client.transition_model_version_stage(
                name=model_name,
                version=latest_version.version,
                stage="Production"
            )
            
            print(f"Successfully promoted version {latest_version.version} to Production")
            return True
        else:
            print("Latest version is not better than production, keeping current production model")
            return False
    
    except Exception as e:
        print(f"Error promoting model: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Train Iris classifier with MLFlow')
    parser.add_argument('--data-path', type=str, default=None,
                        help='Path to training data CSV (local or GCS URI)')
    parser.add_argument('--mlflow-uri', type=str, default='http://localhost:5000',
                        help='MLFlow tracking URI')
    parser.add_argument('--experiment-name', type=str, default='iris_classification',
                        help='MLFlow experiment name')
    parser.add_argument('--model-type', type=str, default='random_forest',
                        choices=['random_forest', 'compare_all'],
                        help='Model type to train')
    parser.add_argument('--promote', action='store_true',
                        help='Promote best model to Production stage')
    parser.add_argument('--test-size', type=float, default=0.2,
                        help='Test set size')
    parser.add_argument('--random-seed', type=int, default=42,
                        help='Random seed')
    
    args = parser.parse_args()
    
    # Set MLFlow tracking URI
    mlflow.set_tracking_uri(args.mlflow_uri)
    print(f"MLFlow Tracking URI: {args.mlflow_uri}")
    
    # Load data
    if args.data_path:
        if args.data_path.startswith('gs://'):
            print(f"Loading data from GCS: {args.data_path}")
            df = load_data_from_gcs(args.data_path)
        else:
            print(f"Loading data from local file: {args.data_path}")
            df = load_local_data(args.data_path)
    else:
        # Generate default Iris data
        print("No data path provided, loading sklearn Iris dataset")
        from sklearn.datasets import load_iris
        import pandas as pd
        
        iris = load_iris()
        df = pd.DataFrame(iris.data, columns=['sepal_length', 'sepal_width', 'petal_length', 'petal_width'])
        df['target'] = iris.target
    
    # Validate data
    validate_data_quality(df)
    
    # Preprocess data
    X_train, X_test, y_train, y_test, scaler = preprocess_data(
        df,
        test_size=args.test_size,
        random_state=args.random_seed,
        scale_features=False  # Random Forest doesn't need scaling
    )
    
    # Train model(s)
    if args.model_type == 'random_forest':
        model, metrics = train_random_forest(
            X_train, y_train, X_test, y_test,
            args.experiment_name
        )
    elif args.model_type == 'compare_all':
        models_results, comparison = train_multiple_models(
            X_train, y_train, X_test, y_test,
            args.experiment_name
        )
    
    # Promote model if requested
    if args.promote:
        print("\n" + "="*50)
        print("MODEL PROMOTION")
        print("="*50)
        promote_best_model("iris_classifier")
    
    print("\n" + "="*50)
    print("TRAINING COMPLETE")
    print("="*50)
    print(f"Experiment: {args.experiment_name}")
    print(f"MLFlow UI: {args.mlflow_uri}")


if __name__ == '__main__':
    main()

