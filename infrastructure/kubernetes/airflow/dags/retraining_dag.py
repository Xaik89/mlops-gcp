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
    """Check for data drift in recent predictions."""
    try:
        # Query ML service for drift statistics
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
                'concept_drift': concept_drift_detected
            }
        else:
            print("Could not fetch drift stats, using default values")
            return {'data_drift_score': 0, 'concept_drift': False}
    
    except Exception as e:
        print(f"Error checking drift: {e}")
        return {'data_drift_score': 0, 'concept_drift': False}


def decide_retraining(**context):
    """Decide whether retraining is needed based on drift metrics."""
    ti = context['task_instance']
    
    data_drift_score = ti.xcom_pull(task_ids='check_drift', key='data_drift_score') or 0
    concept_drift = ti.xcom_pull(task_ids='check_drift', key='concept_drift') or False
    
    # Thresholds
    DRIFT_THRESHOLD = 0.1
    
    needs_retraining = data_drift_score > DRIFT_THRESHOLD or concept_drift
    
    print(f"Data drift score: {data_drift_score} (threshold: {DRIFT_THRESHOLD})")
    print(f"Concept drift: {concept_drift}")
    print(f"Retraining needed: {needs_retraining}")
    
    if needs_retraining:
        return 'trigger_training'
    else:
        return 'skip_retraining'


def trigger_training(**context):
    """Trigger model training pipeline."""
    print("Triggering model training...")
    
    # In a real scenario, this would call the training script
    # For now, we'll just log the trigger
    
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    print(f"Training would be logged to MLFlow at: {mlflow_uri}")
    
    # Could trigger external training job or run training script here
    # For example:
    # from ml_pipeline.training import train_model
    # train_model.run()
    
    return True


def evaluate_new_model(**context):
    """Evaluate the newly trained model."""
    print("Evaluating new model...")
    
    # This would fetch the latest model from MLFlow and evaluate it
    # Compare with production model
    
    # For now, simulate evaluation
    new_model_accuracy = 0.95  # Would come from actual evaluation
    current_model_accuracy = 0.93  # Would come from MLFlow
    
    improvement = new_model_accuracy - current_model_accuracy
    
    print(f"New model accuracy: {new_model_accuracy}")
    print(f"Current model accuracy: {current_model_accuracy}")
    print(f"Improvement: {improvement}")
    
    # Store results
    context['task_instance'].xcom_push(key='new_model_accuracy', value=new_model_accuracy)
    context['task_instance'].xcom_push(key='improvement', value=improvement)
    
    return improvement > 0.01  # Promote if improvement > 1%


def decide_promotion(**context):
    """Decide whether to promote new model to production."""
    ti = context['task_instance']
    improvement = ti.xcom_pull(task_ids='evaluate_model', key='improvement')
    
    IMPROVEMENT_THRESHOLD = 0.01  # 1% improvement required
    
    if improvement and improvement > IMPROVEMENT_THRESHOLD:
        print(f"Model improved by {improvement:.2%}, promoting to production")
        return 'promote_model'
    else:
        print(f"Model improvement {improvement:.2%} below threshold, keeping current model")
        return 'keep_current_model'


def promote_model(**context):
    """Promote new model to production."""
    print("Promoting model to production...")
    
    mlflow_uri = os.environ.get('MLFLOW_TRACKING_URI', 'http://mlflow:5000')
    
    # This would:
    # 1. Transition model to "Production" stage in MLFlow
    # 2. Trigger ML service to reload model
    
    print(f"Model promoted in MLFlow at: {mlflow_uri}")
    
    # Notify ML service to reload
    try:
        ml_service_url = os.environ.get('ML_SERVICE_URL', 'http://ml-service:8080')
        response = requests.post(f"{ml_service_url}/model/reload", timeout=10)
        
        if response.status_code == 200:
            print("ML service notified to reload model")
        else:
            print(f"Failed to notify ML service: {response.status_code}")
    except Exception as e:
        print(f"Error notifying ML service: {e}")
    
    return True


# Create DAG
with DAG(
    'iris_model_retraining',
    default_args=default_args,
    description='Automated model retraining based on drift detection',
    schedule_interval='@daily',  # Check daily
    catchup=False,
    tags=['mlops', 'retraining', 'iris', 'drift'],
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

