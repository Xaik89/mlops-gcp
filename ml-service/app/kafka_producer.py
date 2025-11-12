"""
Kafka producer for ML Service events.
"""
import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from kafka import KafkaProducer
from kafka.errors import KafkaError

logger = logging.getLogger(__name__)

# Configuration
KAFKA_BOOTSTRAP_SERVERS = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
KAFKA_ENABLED = os.environ.get("KAFKA_ENABLED", "true").lower() == "true"


class MLKafkaProducer:
    """Kafka producer for ML events."""
    
    def __init__(self):
        """Initialize Kafka producer."""
        self.enabled = KAFKA_ENABLED
        self.producer: Optional[KafkaProducer] = None
        
        if self.enabled:
            try:
                self.producer = KafkaProducer(
                    bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
                    value_serializer=lambda v: json.dumps(v).encode('utf-8'),
                    acks=1,  # Wait for leader acknowledgement
                    retries=3,
                    max_in_flight_requests_per_connection=5
                )
                logger.info(f"Kafka producer initialized: {KAFKA_BOOTSTRAP_SERVERS}")
            except Exception as e:
                logger.error(f"Failed to initialize Kafka producer: {e}")
                self.enabled = False
        else:
            logger.info("Kafka producer disabled")
    
    def send_event(self, topic: str, event_data: Dict[str, Any]) -> bool:
        """
        Send an event to Kafka.
        
        Args:
            topic: Kafka topic name
            event_data: Event data to send
            
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.enabled or not self.producer:
            logger.debug(f"Kafka disabled, skipping event to {topic}")
            return False
        
        try:
            # Add timestamp if not present
            if 'timestamp' not in event_data:
                event_data['timestamp'] = datetime.utcnow().isoformat()
            
            # Send asynchronously
            future = self.producer.send(topic, value=event_data)
            
            # Wait for confirmation (with timeout)
            record_metadata = future.get(timeout=10)
            
            logger.info(
                f"Event sent to {topic}: "
                f"partition={record_metadata.partition}, "
                f"offset={record_metadata.offset}"
            )
            return True
        
        except KafkaError as e:
            logger.error(f"Failed to send event to {topic}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error sending event to {topic}: {e}")
            return False
    
    def send_prediction_event(
        self,
        features: Dict[str, float],
        predicted_class: int,
        predicted_class_name: str,
        probabilities: Dict[str, float],
        confidence: float,
        model_version: Optional[str] = None
    ) -> bool:
        """Send a prediction event."""
        event = {
            "event_type": "prediction",
            "source": "ml-service",
            "model": "iris_classifier",
            "model_version": model_version,
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "sepal_length": features.get("sepal_length"),
                "sepal_width": features.get("sepal_width"),
                "petal_length": features.get("petal_length"),
                "petal_width": features.get("petal_width"),
                "predicted_class": predicted_class,
                "predicted_class_name": predicted_class_name,
                "probabilities": probabilities,
                "confidence": confidence
            }
        }
        
        return self.send_event("ml-predictions", event)
    
    def send_drift_alert(
        self,
        drift_score: float,
        concept_drift: bool,
        n_drifted_features: int,
        n_features: int,
        current_samples: int,
        reference_samples: int,
        drifted_features: list = None
    ) -> bool:
        """Send a drift detection alert."""
        event = {
            "event_type": "drift_alert",
            "source": "ml-service",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "drift_score": drift_score,
                "concept_drift": concept_drift,
                "n_drifted_features": n_drifted_features,
                "n_features": n_features,
                "current_samples": current_samples,
                "reference_samples": reference_samples,
                "drifted_features": drifted_features or []
            }
        }
        
        return self.send_event("drift-alerts", event)
    
    def close(self):
        """Close the Kafka producer."""
        if self.producer:
            try:
                self.producer.flush()
                self.producer.close()
                logger.info("Kafka producer closed")
            except Exception as e:
                logger.error(f"Error closing Kafka producer: {e}")


# Global producer instance
_producer: Optional[MLKafkaProducer] = None


def get_kafka_producer() -> MLKafkaProducer:
    """Get or create the global Kafka producer."""
    global _producer
    if _producer is None:
        _producer = MLKafkaProducer()
    return _producer

