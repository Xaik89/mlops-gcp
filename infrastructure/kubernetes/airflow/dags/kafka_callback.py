"""
Airflow Kafka callbacks for sending DAG events to Kafka.
"""
import os
import json
import logging
from datetime import datetime
from typing import Dict, Any
from kafka import KafkaProducer
from kafka.errors import KafkaError
from airflow.models import TaskInstance
from airflow.utils.state import State

logger = logging.getLogger(__name__)

# Configuration
KAFKA_BOOTSTRAP_SERVERS = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_ENABLED = os.environ.get("KAFKA_ENABLED", "true").lower() == "true"

# Global producer (initialized lazily)
_kafka_producer = None


def get_kafka_producer():
    """Get or create Kafka producer."""
    global _kafka_producer
    
    if not KAFKA_ENABLED:
        return None
    
    if _kafka_producer is None:
        try:
            _kafka_producer = KafkaProducer(
                bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                acks=1,
                retries=3
            )
            logger.info(f"Kafka producer initialized: {KAFKA_BOOTSTRAP_SERVERS}")
        except Exception as e:
            logger.error(f"Failed to initialize Kafka producer: {e}")
            return None
    
    return _kafka_producer


def send_kafka_event(topic: str, event_data: Dict[str, Any]):
    """Send event to Kafka."""
    producer = get_kafka_producer()
    
    if not producer:
        logger.debug(f"Kafka disabled, skipping event to {topic}")
        return
    
    try:
        if 'timestamp' not in event_data:
            event_data['timestamp'] = datetime.utcnow().isoformat()
        
        future = producer.send(topic, value=event_data)
        future.get(timeout=10)
        
        logger.info(f"Event sent to {topic}: {event_data.get('event_type')}")
    except Exception as e:
        logger.error(f"Failed to send event to {topic}: {e}")


def dag_success_callback(context):
    """Callback for successful DAG runs."""
    dag = context.get('dag')
    dag_run = context.get('dag_run')
    
    event = {
        "event_type": "dag_completed",
        "source": "airflow",
        "timestamp": datetime.utcnow().isoformat(),
        "data": {
            "dag_id": dag.dag_id,
            "run_id": dag_run.run_id,
            "status": "success",
            "execution_date": dag_run.execution_date.isoformat() if dag_run.execution_date else None,
            "start_date": dag_run.start_date.isoformat() if dag_run.start_date else None,
            "end_date": dag_run.end_date.isoformat() if dag_run.end_date else None,
            "duration": str(dag_run.end_date - dag_run.start_date) if dag_run.end_date and dag_run.start_date else None
        }
    }
    
    send_kafka_event("dag-events", event)


def dag_failure_callback(context):
    """Callback for failed DAG runs."""
    dag = context.get('dag')
    dag_run = context.get('dag_run')
    exception = context.get('exception', 'Unknown error')
    
    event = {
        "event_type": "dag_failed",
        "source": "airflow",
        "timestamp": datetime.utcnow().isoformat(),
        "data": {
            "dag_id": dag.dag_id,
            "run_id": dag_run.run_id,
            "status": "failed",
            "execution_date": dag_run.execution_date.isoformat() if dag_run.execution_date else None,
            "start_date": dag_run.start_date.isoformat() if dag_run.start_date else None,
            "end_date": dag_run.end_date.isoformat() if dag_run.end_date else None,
            "error": str(exception)
        }
    }
    
    send_kafka_event("dag-events", event)


def send_training_event(
    model_name: str,
    experiment_name: str,
    run_id: str,
    metrics: Dict[str, float],
    model_version: str = None,
    promoted: bool = False
):
    """Send training completion event to Kafka."""
    event = {
        "event_type": "training_completed",
        "source": "airflow",
        "timestamp": datetime.utcnow().isoformat(),
        "data": {
            "model_name": model_name,
            "experiment_name": experiment_name,
            "run_id": run_id,
            "model_version": model_version,
            "promoted": promoted,
            **metrics  # Include accuracy, f1_macro, etc.
        }
    }
    
    send_kafka_event("training-events", event)

