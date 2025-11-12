"""
Airflow DAG for daily Iris data ingestion.

This DAG:
1. Generates new Iris data with synthetic variations
2. Validates the data quality
3. Uploads data to GCS
4. Triggers preprocessing if needed
"""
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
import os
import sys
import pandas as pd
import numpy as np

# Make Kafka callbacks optional
try:
    from kafka_callback import dag_success_callback, dag_failure_callback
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


def generate_iris_batch(**context):
    """Generate a batch of Iris data with some variation."""
    from sklearn.datasets import load_iris
    
    # Load base Iris dataset
    iris = load_iris()
    X = iris.data
    y = iris.target
    
    # Sample with some randomness
    execution_date = context['execution_date']
    seed = int(execution_date.timestamp()) % 10000
    np.random.seed(seed)
    
    n_samples = 50  # Daily batch size
    indices = np.random.choice(len(X), size=n_samples, replace=True)
    X_sampled = X[indices]
    y_sampled = y[indices]
    
    # Add small noise to simulate natural variation
    noise = np.random.normal(0, 0.05, X_sampled.shape)
    X_sampled = X_sampled + noise
    X_sampled = np.maximum(X_sampled, 0.1)  # Keep non-negative
    
    # Create DataFrame
    feature_names = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    df = pd.DataFrame(X_sampled, columns=feature_names)
    df['target'] = y_sampled
    df['target_name'] = df['target'].map({0: 'setosa', 1: 'versicolor', 2: 'virginica'})
    df['timestamp'] = execution_date
    df['batch_id'] = execution_date.strftime('%Y%m%d')
    
    # Save locally
    output_path = f"/tmp/iris_batch_{df['batch_id'].iloc[0]}.csv"
    df.to_csv(output_path, index=False)
    
    # Push to XCom for next task
    context['task_instance'].xcom_push(key='output_path', value=output_path)
    context['task_instance'].xcom_push(key='n_samples', value=len(df))
    
    print(f"Generated {len(df)} samples, saved to {output_path}")
    return output_path


def validate_data(**context):
    """Validate data quality."""
    ti = context['task_instance']
    output_path = ti.xcom_pull(task_ids='generate_data', key='output_path')
    
    df = pd.read_csv(output_path)
    
    # Basic validation checks
    assert len(df) > 0, "No data generated"
    assert df.isnull().sum().sum() == 0, "Missing values detected"
    assert (df['target'].isin([0, 1, 2])).all(), "Invalid target values"
    
    # Feature range validation
    for col in ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']:
        assert df[col].min() >= 0, f"{col} has negative values"
        assert df[col].max() < 100, f"{col} has unrealistic values"
    
    print(f"Validation passed for {len(df)} samples")
    return True


def upload_to_gcs(**context):
    """Upload data to GCS bucket."""
    from google.cloud import storage
    
    ti = context['task_instance']
    output_path = ti.xcom_pull(task_ids='generate_data', key='output_path')
    execution_date = context['execution_date']
    
    # Get GCS bucket name from environment (use ML data bucket)
    bucket_name = os.environ.get('GCS_ML_DATA_BUCKET_NAME') or os.environ.get('GCS_BUCKET_NAME')
    if not bucket_name:
        print("Warning: GCS_ML_DATA_BUCKET_NAME not set, skipping upload")
        return
    
    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        
        # Upload to GCS with date-based path
        gcs_path = f"data/iris/raw/{execution_date.strftime('%Y/%m/%d')}/iris_batch_{execution_date.strftime('%Y%m%d')}.csv"
        blob = bucket.blob(gcs_path)
        blob.upload_from_filename(output_path)
        
        gcs_uri = f"gs://{bucket_name}/{gcs_path}"
        print(f"Uploaded to {gcs_uri}")
        
        ti.xcom_push(key='gcs_uri', value=gcs_uri)
        return gcs_uri
    except Exception as e:
        print(f"Error uploading to GCS: {e}")
        raise


def log_statistics(**context):
    """Log data statistics."""
    ti = context['task_instance']
    output_path = ti.xcom_pull(task_ids='generate_data', key='output_path')
    
    df = pd.read_csv(output_path)
    
    print("\n=== Data Statistics ===")
    print(f"Total samples: {len(df)}")
    print(f"\nTarget distribution:")
    print(df['target_name'].value_counts())
    print(f"\nFeature statistics:")
    print(df[['sepal_length', 'sepal_width', 'petal_length', 'petal_width']].describe())


# Create DAG
with DAG(
    'iris_data_ingestion',
    default_args=default_args,
    description='Daily Iris data ingestion pipeline',
    schedule_interval='@daily',
    catchup=False,
    tags=['mlops', 'ingestion', 'iris'],
) as dag:
    
    generate_task = PythonOperator(
        task_id='generate_data',
        python_callable=generate_iris_batch,
        provide_context=True,
    )
    
    validate_task = PythonOperator(
        task_id='validate_data',
        python_callable=validate_data,
        provide_context=True,
    )
    
    upload_task = PythonOperator(
        task_id='upload_to_gcs',
        python_callable=upload_to_gcs,
        provide_context=True,
    )
    
    stats_task = PythonOperator(
        task_id='log_statistics',
        python_callable=log_statistics,
        provide_context=True,
    )
    
    # Define task dependencies
    generate_task >> validate_task >> upload_task >> stats_task

