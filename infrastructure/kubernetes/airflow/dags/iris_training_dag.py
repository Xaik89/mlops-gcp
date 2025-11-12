"""
Airflow DAG for training Iris model using PythonOperator.

This DAG uses the existing ml-pipeline/training/train_model.py code.
No code duplication - imports and calls the actual training functions.

Alternative: Use iris_training_dag_k8s.py if you prefer KubernetesPodOperator.
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import os
import sys

# Make Kafka callbacks optional
try:
    from kafka_callback import dag_success_callback, dag_failure_callback, send_training_event
    KAFKA_AVAILABLE = True
except ImportError:
    print("Warning: Kafka not available, DAG callbacks disabled")
    dag_success_callback = None
    dag_failure_callback = None
    KAFKA_AVAILABLE = False


default_args = {
    'owner': 'mlops',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': False,
    'email_on_retry': False,
    'retries': 1,
    'retry_delay': timedelta(minutes=5),
}

# Add Kafka callbacks if available
if KAFKA_AVAILABLE:
    default_args['on_success_callback'] = dag_success_callback
    default_args['on_failure_callback'] = dag_failure_callback


def train_model_task(**context):
    """
    Train model using existing ml-pipeline/training/train_model.py code.
    
    This function imports and uses the actual training code from ml-pipeline,
    avoiding any code duplication.
    """
    # Add ml-pipeline to Python path if not already there
    # Try common locations where ml-pipeline might be mounted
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
    
    # If ml-pipeline is not found in common locations, try to find it relative to current file
    if not ml_pipeline_path:
        # Try to find ml-pipeline directory relative to workspace root
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # Go up from dags/ to find ml-pipeline
        workspace_root = os.path.abspath(os.path.join(current_dir, '..', '..', '..'))
        ml_pipeline_candidate = os.path.join(workspace_root, 'ml-pipeline')
        if os.path.exists(ml_pipeline_candidate):
            ml_pipeline_path = ml_pipeline_candidate
            if ml_pipeline_path not in sys.path:
                sys.path.insert(0, os.path.dirname(ml_pipeline_path))
    
    if not ml_pipeline_path:
        raise ImportError(
            "Could not find ml-pipeline directory. "
            "Please ensure ml-pipeline code is available in one of these locations: "
            + ", ".join(possible_paths) +
            " or mount it as a volume in Airflow deployment."
        )
    
    print(f"Using ml-pipeline from: {ml_pipeline_path}")
    
    # Import the actual training code
    try:
        from training.train_model import (
            train_random_forest,
            promote_best_model
        )
        from training.preprocess import (
            load_data_from_gcs,
            load_local_data,
            preprocess_data,
            validate_data_quality
        )
    except ImportError as e:
        raise ImportError(
            f"Could not import training modules from ml-pipeline. "
            f"Error: {e}. "
            f"Make sure ml-pipeline/training/ is accessible and dependencies are installed."
        )
    
    # Get configuration from environment
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    gcs_bucket = os.environ.get('GCS_ML_DATA_BUCKET_NAME') or os.environ.get('GCS_BUCKET_NAME')
    
    # Find latest data from GCS (optional - will use default Iris data if not found)
    data_path = None
    if gcs_bucket:
        try:
            from google.cloud import storage
            client = storage.Client()
            bucket = client.bucket(gcs_bucket)
            blobs = list(bucket.list_blobs(prefix='data/iris/raw/'))
            if blobs:
                # Get most recent file
                latest_blob = sorted(blobs, key=lambda x: x.time_created, reverse=True)[0]
                data_path = f"gs://{gcs_bucket}/{latest_blob.name}"
                print(f"Using data from GCS: {data_path}")
        except Exception as e:
            print(f"Could not find data in GCS: {e}. Will use default Iris dataset.")
    
    # Load data using existing preprocess functions
    if data_path:
        if data_path.startswith('gs://'):
            print(f"Loading data from GCS: {data_path}")
            df = load_data_from_gcs(data_path)
        else:
            print(f"Loading data from local file: {data_path}")
            df = load_local_data(data_path)
    else:
        # Use default Iris data (same as train_model.py does)
        print("No data path provided, loading sklearn Iris dataset")
        from sklearn.datasets import load_iris
        import pandas as pd
        
        iris = load_iris()
        df = pd.DataFrame(iris.data, columns=['sepal_length', 'sepal_width', 'petal_length', 'petal_width'])
        df['target'] = iris.target
    
    # Validate and preprocess using existing functions
    validate_data_quality(df)
    X_train, X_test, y_train, y_test, scaler = preprocess_data(
        df,
        test_size=0.2,
        random_state=42,
        scale_features=False  # Random Forest doesn't need scaling
    )
    
    # Train model using existing training function
    print("\n" + "="*50)
    print("TRAINING MODEL USING ml-pipeline/training/train_model.py")
    print("="*50)
    
    model, metrics = train_random_forest(
        X_train, y_train, X_test, y_test,
        experiment_name='iris_classification'
    )
    
    # Promote model using existing promotion function
    print("\n" + "="*50)
    print("PROMOTING MODEL TO PRODUCTION")
    print("="*50)
    
    promoted = promote_best_model("iris_classifier", threshold=0.0)
    
    # Send Kafka event if promotion succeeded
    if promoted and KAFKA_AVAILABLE:
        try:
            import mlflow
            from mlflow.tracking import MlflowClient
            client = MlflowClient()
            versions = client.search_model_versions(f"name='iris_classifier'")
            if versions:
                latest = sorted(versions, key=lambda x: int(x.version), reverse=True)[0]
                run_id = mlflow.active_run().info.run_id if mlflow.active_run() else None
                send_training_event(
                    model_name="iris_classifier",
                    experiment_name="iris_classification",
                    run_id=run_id or "unknown",
                    metrics={'accuracy': metrics.get('accuracy', 0)},
                    model_version=latest.version,
                    promoted=True
                )
        except Exception as e:
            print(f"Could not send training event: {e}")
    
    print("\n" + "="*50)
    print("TRAINING COMPLETE")
    print("="*50)
    print(f"MLFlow URI: {mlflow_uri}")
    print(f"Model registered: iris_classifier")
    
    return True


# Create DAG
with DAG(
    'iris_training',
    default_args=default_args,
    description='Train Iris model using ml-pipeline/training code (no duplication)',
    schedule_interval=None,  # Trigger manually
    catchup=False,
    tags=['mlops', 'training', 'iris'],
) as dag:
    
    train_task = PythonOperator(
        task_id='train_iris_model',
        python_callable=train_model_task,
        provide_context=True,
    )

