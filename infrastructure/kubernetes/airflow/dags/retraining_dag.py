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
    
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(mlflow_uri)
    client = MlflowClient()
    # A missing registered name on first use returns no matching versions.
    exists = client.search_model_versions("name='iris_classifier'", max_results=1)
    has_production_model = bool(
        exists and client.get_latest_versions("iris_classifier", stages=["Production"])
    )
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


def _pipeline_path():
    import sys
    from pathlib import Path

    for folder in [
        os.environ.get("ML_PIPELINE_PATH"),
        "/app/ml-pipeline", "/opt/airflow/ml-pipeline", "/workspace/ml-pipeline",
        Path(__file__).resolve().parent.joinpath("../../../../ml-pipeline"),
    ]:
        if folder and (Path(folder) / "training" / "promotion.py").is_file():
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
            return
    raise ImportError("Mount ml-pipeline and set ML_PIPELINE_PATH on Airflow workers")


def trigger_training(**context):
    _pipeline_path()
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
    
    model, metrics, identity = train_random_forest(
        X_train, y_train, X_test, y_test,
        experiment_name='iris_classification'
    )
    
    context['task_instance'].xcom_push(key="candidate", value=identity)
    print(f"Training completed: {identity}, accuracy={metrics['accuracy']}")
    return True


def _client():
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000"))
    return MlflowClient()


def evaluate_new_model(**context):
    _pipeline_path()
    from training.promotion import evaluate_candidate

    ti = context["task_instance"]
    identity = ti.xcom_pull(task_ids="trigger_training", key="candidate")
    decision = evaluate_candidate(_client(), "iris_classifier", **identity)
    print(decision)
    ti.xcom_push(key="decision", value=decision)


def decide_promotion(**context):
    ti = context["task_instance"]
    decision = ti.xcom_pull(task_ids="evaluate_model", key="decision")
    return "promote_model" if decision["promote"] else "keep_current_model"


def promote_model(**context):
    _pipeline_path()
    from training.promotion import promote_best_model

    ti = context["task_instance"]
    decision = ti.xcom_pull(task_ids="evaluate_model", key="decision")
    candidate = decision["candidate"]
    if ti.xcom_pull(task_ids="trigger_training", key="candidate") != {
        "version": candidate["version"], "run_id": candidate["run_id"]
    }:
        raise RuntimeError("Training and evaluation refer to different candidates")
    if not promote_best_model(_client(), decision):
        raise RuntimeError("Candidate did not pass the promotion gate")
    send_training_event(
        model_name=decision["name"], experiment_name="iris_classification",
        run_id=candidate["run_id"], metrics={"accuracy": candidate["accuracy"]},
        model_version=candidate["version"], promoted=True,
    )
    return True


def reload_service(**context):
    """Retry the reload independently of the registry transition."""
    ti = context["task_instance"]
    decision = ti.xcom_pull(task_ids="evaluate_model", key="decision")
    url = os.environ.get("ML_SERVICE_URL", "http://ml-service:8080")
    response = requests.post(f"{url}/model/reload", timeout=10)
    response.raise_for_status()
    actual = response.json()["model_info"]
    if (actual["model_name"] != decision["name"]
            or actual["model_version"] != decision["candidate"]["version"]
            or actual["run_id"] != decision["candidate"]["run_id"]):
        raise RuntimeError("The service did not load the approved model")


# Create DAG
with DAG(
    'iris_model_retraining',
    default_args=default_args,
    description='Model training and retraining (initial training + drift-based retraining)',
    schedule_interval='@daily',  # Check daily
    catchup=False,
    max_active_runs=1,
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
    
    reload_task = PythonOperator(
        task_id='reload_service',
        python_callable=reload_service,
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
    promote_task >> reload_task >> end_task
    keep_current_task >> end_task

