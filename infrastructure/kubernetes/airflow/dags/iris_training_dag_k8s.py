"""
Airflow DAG for training Iris model using KubernetesPodOperator.

This DAG uses the PROPER approach:
- Runs training in a dedicated Kubernetes pod
- Uses your actual ml-pipeline/training/train_model.py code
- No code duplication!
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.kubernetes_pod import KubernetesPodOperator
from kafka_callback import dag_success_callback, dag_failure_callback
import os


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


# Create DAG
with DAG(
    'iris_training_k8s',
    default_args=default_args,
    description='Train Iris model using KubernetesPodOperator (uses ml-pipeline code)',
    schedule_interval=None,  # Trigger manually
    catchup=False,
    tags=['mlops', 'training', 'iris', 'kubernetes'],
) as dag:
    
    # This approach would require:
    # 1. Building a Docker image with ml-pipeline code
    # 2. Pushing to your artifact registry
    # 3. Running training in that container
    
    train_model = KubernetesPodOperator(
        task_id='train_iris_model',
        name='iris-training-pod',
        namespace='default',
        # This image needs to be built with ml-pipeline code!
        # See below for how to build it
        image='us-central1-docker.pkg.dev/mlops-e2e-477618/mlops-e2e-repo/ml-training:latest',
        cmds=['/bin/bash', '-c'],
        arguments=[
            """
            cd /app && \
            python ml-pipeline/training/train_model.py \
              --mlflow-uri http://mlflow:5000 \
              --experiment-name iris_classification \
              --promote
            """
        ],
        env_vars={
            'MLFLOW_TRACKING_URI': os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000'),
            'GCS_BUCKET_NAME': os.environ.get('GCS_BUCKET_NAME', ''),
        },
        # Mount GCS credentials if needed
        # volumes=[...],
        # volume_mounts=[...],
        get_logs=True,
        is_delete_operator_pod=True,
        in_cluster=True,
        startup_timeout_seconds=600,
    )

