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


def train_model_task(**context):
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
    
    import mlflow
    mlflow.set_tracking_uri(mlflow_uri)
    _, metrics, identity = train_random_forest(
        X_train, y_train, X_test, y_test, experiment_name="iris_classification"
    )
    # Keep the scheduled retraining DAG as the single Airflow promotion writer.
    print(f"Registered {identity}, accuracy={metrics['accuracy']}")
    return identity


# Create DAG
with DAG(
    'iris_training',
    default_args=default_args,
    description='Train and register an Iris candidate without changing Production',
    schedule_interval=None,  # Trigger manually
    catchup=False,
    tags=['mlops', 'training', 'iris'],
) as dag:
    
    train_task = PythonOperator(
        task_id='train_iris_model',
        python_callable=train_model_task,
        provide_context=True,
    )

