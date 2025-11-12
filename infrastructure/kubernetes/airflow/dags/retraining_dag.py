"""
Airflow DAG for automated model retraining based on drift detection.

This DAG:
1. Checks for data/concept drift
2. Evaluates current model performance
3. Triggers retraining if thresholds exceeded
4. Evaluates new model and promotes if better
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.dummy import DummyOperator
import os
import requests
from kafka_callback import dag_success_callback, dag_failure_callback, send_training_event


default_args = {
    'owner': 'mlops',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
    'on_success_callback': dag_success_callback,
    'on_failure_callback': dag_failure_callback,
}


def check_drift_metrics(**context):
    """Check for data drift in recent predictions and if production model exists."""
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    
    # First, check if a production model exists
    has_production_model = False
    try:
        import mlflow
        from mlflow.tracking import MlflowClient
        
        mlflow.set_tracking_uri(mlflow_uri)
        client = MlflowClient()
        
        versions = client.search_model_versions(f"name='iris_classifier'")
        prod_versions = [v for v in versions if v.current_stage == "Production"]
        
        if prod_versions:
            has_production_model = True
            print(f"✅ Production model exists: version {prod_versions[0].version}")
        else:
            print("⚠️  No production model exists - initial training will be triggered")
    except Exception as e:
        print(f"Could not check for production model: {e}")
    
    context['task_instance'].xcom_push(key='has_production_model', value=has_production_model)
    
    # If no production model, skip drift check (will trigger training anyway)
    if not has_production_model:
        context['task_instance'].xcom_push(key='data_drift_score', value=0)
        context['task_instance'].xcom_push(key='concept_drift', value=False)
        return {'data_drift_score': 0, 'concept_drift': False, 'has_production_model': False}
    
    # Check for drift in predictions
    try:
        ml_service_url = os.environ.get('ML_SERVICE_URL', 'http://ml-service:8080')
        response = requests.get(f"{ml_service_url}/drift/stats", timeout=10)
        
        if response.status_code == 200:
            stats = response.json()
            
            data_drift_score = stats.get('data_drift_score', 0)
            concept_drift_detected = stats.get('concept_drift', False)
            
            print(f"Data drift score: {data_drift_score}")
            print(f"Concept drift detected: {concept_drift_detected}")
            
            # Store in XCom
            context['task_instance'].xcom_push(key='data_drift_score', value=data_drift_score)
            context['task_instance'].xcom_push(key='concept_drift', value=concept_drift_detected)
            
            return {
                'data_drift_score': data_drift_score,
                'concept_drift': concept_drift_detected,
                'has_production_model': True
            }
        else:
            print("Could not fetch drift stats, using default values")
            return {'data_drift_score': 0, 'concept_drift': False, 'has_production_model': True}
    
    except Exception as e:
        print(f"Error checking drift: {e}")
        return {'data_drift_score': 0, 'concept_drift': False, 'has_production_model': True}


def decide_retraining(**context):
    """
    Decide whether training/retraining is needed.
    
    Training is triggered if:
    1. No production model exists (initial training), OR
    2. Data drift exceeds threshold, OR
    3. Concept drift is detected
    """
    ti = context['task_instance']
    
    has_production_model = ti.xcom_pull(task_ids='check_drift', key='has_production_model')
    data_drift_score = ti.xcom_pull(task_ids='check_drift', key='data_drift_score') or 0
    concept_drift = ti.xcom_pull(task_ids='check_drift', key='concept_drift') or False
    
    print("="*60)
    print("DECIDING WHETHER TO TRAIN/RETRAIN")
    print("="*60)
    
    # Case 1: No production model exists - always train
    if not has_production_model:
        print("✅ No production model exists - triggering initial training")
        return 'trigger_training'
    
    # Case 2: Check drift thresholds for retraining
    DRIFT_THRESHOLD = 0.1
    
    needs_retraining = data_drift_score > DRIFT_THRESHOLD or concept_drift
    
    print(f"Production model exists: Yes")
    print(f"Data drift score: {data_drift_score} (threshold: {DRIFT_THRESHOLD})")
    print(f"Concept drift: {concept_drift}")
    print(f"Retraining needed: {needs_retraining}")
    
    if needs_retraining:
        print("✅ Drift detected - triggering retraining")
        return 'trigger_training'
    else:
        print("✅ No drift detected - skipping retraining")
        return 'skip_retraining'


def trigger_training(**context):
    """
    Trigger model training pipeline using real ml-pipeline/training code.
    This works for both initial training and retraining.
    """
    import sys
    
    # Add ml-pipeline to Python path
    possible_paths = [
        '/app/ml-pipeline',
        '/opt/airflow/ml-pipeline',
        '/tmp/ml-pipeline',
        '/workspace/ml-pipeline',
    ]
    
    ml_pipeline_path = None
    for path in possible_paths:
        if os.path.exists(path) and os.path.exists(os.path.join(path, 'training', 'train_model.py')):
            ml_pipeline_path = path
            if path not in sys.path:
                sys.path.insert(0, path)
            break
    
    if not ml_pipeline_path:
        # Try relative path
        current_dir = os.path.dirname(os.path.abspath(__file__))
        workspace_root = os.path.abspath(os.path.join(current_dir, '..', '..', '..'))
        ml_pipeline_candidate = os.path.join(workspace_root, 'ml-pipeline')
        if os.path.exists(ml_pipeline_candidate):
            ml_pipeline_path = ml_pipeline_candidate
            if ml_pipeline_path not in sys.path:
                sys.path.insert(0, os.path.dirname(ml_pipeline_path))
    
    if not ml_pipeline_path:
        raise ImportError(
            "Could not find ml-pipeline directory. "
            "Please ensure ml-pipeline code is available."
        )
    
    print(f"Using ml-pipeline from: {ml_pipeline_path}")
    
    # Import the actual training code
    try:
        from training.train_model import train_random_forest
        from training.preprocess import (
            load_data_from_gcs,
            load_local_data,
            preprocess_data,
            validate_data_quality
        )
    except ImportError as e:
        raise ImportError(
            f"Could not import training modules: {e}. "
            f"Make sure dependencies are installed."
        )
    
    # Get configuration
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    gcs_bucket = os.environ.get('GCS_ML_DATA_BUCKET_NAME') or os.environ.get('GCS_BUCKET_NAME')
    
    print("="*60)
    print("STARTING MODEL TRAINING")
    print("="*60)
    
    # Find latest data from GCS or use default
    data_path = None
    if gcs_bucket:
        try:
            from google.cloud import storage
            client = storage.Client()
            bucket = client.bucket(gcs_bucket)
            blobs = list(bucket.list_blobs(prefix='data/iris/raw/'))
            if blobs:
                latest_blob = sorted(blobs, key=lambda x: x.time_created, reverse=True)[0]
                data_path = f"gs://{gcs_bucket}/{latest_blob.name}"
                print(f"Using data from GCS: {data_path}")
        except Exception as e:
            print(f"Could not find data in GCS: {e}. Using default Iris dataset.")
    
    # Load data
    if data_path:
        if data_path.startswith('gs://'):
            df = load_data_from_gcs(data_path)
        else:
            df = load_local_data(data_path)
    else:
        from sklearn.datasets import load_iris
        import pandas as pd
        
        iris = load_iris()
        df = pd.DataFrame(iris.data, columns=['sepal_length', 'sepal_width', 'petal_length', 'petal_width'])
        df['target'] = iris.target
        print("Using sklearn Iris dataset")
    
    # Validate and preprocess
    validate_data_quality(df)
    X_train, X_test, y_train, y_test, scaler = preprocess_data(
        df,
        test_size=0.2,
        random_state=42,
        scale_features=False
    )
    
    # Train model using actual training code
    import mlflow
    mlflow.set_tracking_uri(mlflow_uri)
    
    model, metrics = train_random_forest(
        X_train, y_train, X_test, y_test,
        experiment_name='iris_classification'
    )
    
    # Store run info in XCom
    run_id = mlflow.active_run().info.run_id if mlflow.active_run() else None
    context['task_instance'].xcom_push(key='run_id', value=run_id)
    context['task_instance'].xcom_push(key='metrics', value=metrics)
    
    print("="*60)
    print("TRAINING COMPLETED SUCCESSFULLY")
    print("="*60)
    print(f"Run ID: {run_id}")
    print(f"Accuracy: {metrics.get('accuracy', 'N/A')}")
    
    return True


def evaluate_new_model(**context):
    """Evaluate the newly trained model and compare with production."""
    print("="*60)
    print("EVALUATING NEW MODEL")
    print("="*60)
    
    ti = context['task_instance']
    metrics = ti.xcom_pull(task_ids='trigger_training', key='metrics')
    
    if not metrics:
        print("Warning: No metrics found from training. Using default.")
        new_model_accuracy = 0.0
    else:
        new_model_accuracy = metrics.get('accuracy', 0.0)
    
    print(f"New model accuracy: {new_model_accuracy:.4f}")
    
    # Get current production model metrics from MLFlow
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    current_model_accuracy = 0.0
    
    try:
        import mlflow
        from mlflow.tracking import MlflowClient
        
        mlflow.set_tracking_uri(mlflow_uri)
        client = MlflowClient()
        
        # Get production model versions
        versions = client.search_model_versions(f"name='iris_classifier'")
        prod_versions = [v for v in versions if v.current_stage == "Production"]
        
        if prod_versions:
            prod_version = prod_versions[0]
            # Get run metrics for production model
            run = client.get_run(prod_version.run_id)
            current_model_accuracy = run.data.metrics.get('accuracy', 0.0)
            print(f"Current production model accuracy: {current_model_accuracy:.4f}")
        else:
            print("No production model exists - this will be the first model")
            current_model_accuracy = 0.0
    except Exception as e:
        print(f"Could not fetch production model metrics: {e}")
        current_model_accuracy = 0.0
    
    improvement = new_model_accuracy - current_model_accuracy
    
    print(f"Improvement: {improvement:.4f} ({improvement*100:.2f}%)")
    
    # Store results
    context['task_instance'].xcom_push(key='new_model_accuracy', value=new_model_accuracy)
    context['task_instance'].xcom_push(key='current_model_accuracy', value=current_model_accuracy)
    context['task_instance'].xcom_push(key='improvement', value=improvement)
    
    return True


def decide_promotion(**context):
    """Decide whether to promote new model to production."""
    ti = context['task_instance']
    improvement = ti.xcom_pull(task_ids='evaluate_model', key='improvement')
    current_model_accuracy = ti.xcom_pull(task_ids='evaluate_model', key='current_model_accuracy')
    
    print("="*60)
    print("DECIDING MODEL PROMOTION")
    print("="*60)
    
    # If no production model exists (initial training), always promote
    if current_model_accuracy == 0.0:
        print("No production model exists - promoting as initial model")
        return 'promote_model'
    
    # For retraining, require improvement threshold
    IMPROVEMENT_THRESHOLD = 0.01  # 1% improvement required
    
    if improvement is not None and improvement > IMPROVEMENT_THRESHOLD:
        print(f"Model improved by {improvement:.2%}, promoting to production")
        return 'promote_model'
    else:
        print(f"Model improvement {improvement:.2%} below threshold {IMPROVEMENT_THRESHOLD:.2%}")
        print("Keeping current production model")
        return 'keep_current_model'


def promote_model(**context):
    """Promote new model to production using real ml-pipeline promotion code."""
    print("="*60)
    print("PROMOTING MODEL TO PRODUCTION")
    print("="*60)
    
    import sys
    
    # Add ml-pipeline to Python path
    possible_paths = [
        '/app/ml-pipeline',
        '/opt/airflow/ml-pipeline',
        '/tmp/ml-pipeline',
        '/workspace/ml-pipeline',
    ]
    
    ml_pipeline_path = None
    for path in possible_paths:
        if os.path.exists(path):
            if path not in sys.path:
                sys.path.insert(0, path)
            ml_pipeline_path = path
            break
    
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    
    try:
        # Import the actual promotion code
        from training.train_model import promote_best_model
        
        # Use real promotion function
        import mlflow
        mlflow.set_tracking_uri(mlflow_uri)
        
        promoted = promote_best_model("iris_classifier", threshold=0.0)
        
        if promoted:
            print("✅ Model successfully promoted to Production in MLFlow")
            
            # Send Kafka event
            try:
                ti = context['task_instance']
                metrics = ti.xcom_pull(task_ids='trigger_training', key='metrics')
                run_id = ti.xcom_pull(task_ids='trigger_training', key='run_id')
                
                from mlflow.tracking import MlflowClient
                client = MlflowClient()
                versions = client.search_model_versions(f"name='iris_classifier'")
                if versions:
                    latest = sorted(versions, key=lambda x: int(x.version), reverse=True)[0]
                    
                    send_training_event(
                        model_name="iris_classifier",
                        experiment_name="iris_classification",
                        run_id=run_id or "unknown",
                        metrics={'accuracy': metrics.get('accuracy', 0) if metrics else 0},
                        model_version=latest.version,
                        promoted=True
                    )
            except Exception as e:
                print(f"Could not send training event: {e}")
        else:
            print("⚠️  Model promotion did not occur")
    
    except ImportError as e:
        print(f"Could not import promotion code: {e}")
        print("Falling back to manual promotion...")
        
        # Fallback: manual promotion
        import mlflow
        from mlflow.tracking import MlflowClient
        
        mlflow.set_tracking_uri(mlflow_uri)
        client = MlflowClient()
        
        versions = client.search_model_versions(f"name='iris_classifier'")
        if versions:
            latest = sorted(versions, key=lambda x: int(x.version), reverse=True)[0]
            
            # Archive old production
            prod_versions = [v for v in versions if v.current_stage == "Production"]
            for pv in prod_versions:
                client.transition_model_version_stage(
                    name="iris_classifier",
                    version=pv.version,
                    stage="Archived"
                )
            
            # Promote new
            client.transition_model_version_stage(
                name="iris_classifier",
                version=latest.version,
                stage="Production"
            )
            print(f"✅ Promoted version {latest.version} to Production")
    
    # Notify ML service to reload
    try:
        ml_service_url = os.environ.get('ML_SERVICE_URL', 'http://ml-service:8080')
        response = requests.post(f"{ml_service_url}/model/reload", timeout=10)
        
        if response.status_code == 200:
            print("✅ ML service notified to reload model")
        else:
            print(f"⚠️  Failed to notify ML service: {response.status_code}")
    except Exception as e:
        print(f"⚠️  Error notifying ML service: {e}")
    
    print("="*60)
    print("PROMOTION COMPLETE")
    print("="*60)
    
    return True


# Create DAG
with DAG(
    'iris_model_retraining',
    default_args=default_args,
    description='Model training and retraining (initial training + drift-based retraining)',
    schedule_interval='@daily',  # Check daily
    catchup=False,
    tags=['mlops', 'training', 'retraining', 'iris', 'drift'],
) as dag:
    
    check_drift_task = PythonOperator(
        task_id='check_drift',
        python_callable=check_drift_metrics,
        provide_context=True,
    )
    
    decide_retraining_task = BranchPythonOperator(
        task_id='decide_retraining',
        python_callable=decide_retraining,
        provide_context=True,
    )
    
    skip_task = DummyOperator(
        task_id='skip_retraining',
    )
    
    trigger_training_task = PythonOperator(
        task_id='trigger_training',
        python_callable=trigger_training,
        provide_context=True,
    )
    
    evaluate_task = PythonOperator(
        task_id='evaluate_model',
        python_callable=evaluate_new_model,
        provide_context=True,
    )
    
    decide_promotion_task = BranchPythonOperator(
        task_id='decide_promotion',
        python_callable=decide_promotion,
        provide_context=True,
    )
    
    promote_task = PythonOperator(
        task_id='promote_model',
        python_callable=promote_model,
        provide_context=True,
    )
    
    keep_current_task = DummyOperator(
        task_id='keep_current_model',
    )
    
    end_task = DummyOperator(
        task_id='end',
        trigger_rule='none_failed_min_one_success',
    )
    
    # Define task dependencies
    check_drift_task >> decide_retraining_task
    decide_retraining_task >> [skip_task, trigger_training_task]
    skip_task >> end_task
    trigger_training_task >> evaluate_task >> decide_promotion_task
    decide_promotion_task >> [promote_task, keep_current_task]
    promote_task >> end_task
    keep_current_task >> end_task

