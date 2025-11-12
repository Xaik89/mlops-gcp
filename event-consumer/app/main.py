"""
Kafka consumer for MLOps events with email notifications.
"""
import os
import json
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from kafka import KafkaConsumer
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
KAFKA_BOOTSTRAP_SERVERS = os.environ.get("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
TOPICS = [
    "ml-predictions",
    "drift-alerts",
    "dag-events",
    "training-events"
]

# Email configuration
SMTP_SERVER = os.environ.get("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
EMAIL_TO = os.environ.get("EMAIL_TO", "")
EMAIL_FROM = os.environ.get("EMAIL_FROM", SMTP_USERNAME)

# Feature flags for which events to send emails for
SEND_EMAIL_PREDICTIONS = os.environ.get("SEND_EMAIL_PREDICTIONS", "false").lower() == "true"
SEND_EMAIL_DRIFT = os.environ.get("SEND_EMAIL_DRIFT", "true").lower() == "true"
SEND_EMAIL_DAG = os.environ.get("SEND_EMAIL_DAG", "true").lower() == "true"
SEND_EMAIL_TRAINING = os.environ.get("SEND_EMAIL_TRAINING", "true").lower() == "true"


def send_email(subject: str, body: str, body_html: str = None):
    """
    Send email notification.
    
    Args:
        subject: Email subject
        body: Plain text body
        body_html: Optional HTML body
    """
    if not SMTP_USERNAME or not EMAIL_TO:
        logger.warning("Email not configured. Skipping email send.")
        logger.info(f"Would have sent email: {subject}")
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = EMAIL_FROM
        msg['To'] = EMAIL_TO
        
        # Attach plain text
        part1 = MIMEText(body, 'plain')
        msg.attach(part1)
        
        # Attach HTML if provided
        if body_html:
            part2 = MIMEText(body_html, 'html')
            msg.attach(part2)
        
        # Send email
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
            server.send_message(msg)
        
        logger.info(f"Email sent: {subject}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return False


def format_prediction_email(event):
    """Format prediction event for email."""
    data = event.get('data', {})
    
    subject = f"🔮 ML Prediction: {data.get('predicted_class_name', 'Unknown')}"
    
    body = f"""
ML Prediction Event

Timestamp: {event.get('timestamp', 'N/A')}
Model: {event.get('model', 'iris_classifier')}
Model Version: {event.get('model_version', 'N/A')}

Predicted Class: {data.get('predicted_class_name', 'N/A')}
Confidence: {data.get('confidence', 0):.2%}

Features:
- Sepal Length: {data.get('sepal_length', 'N/A')}
- Sepal Width: {data.get('sepal_width', 'N/A')}
- Petal Length: {data.get('petal_length', 'N/A')}
- Petal Width: {data.get('petal_width', 'N/A')}

Probabilities:
"""
    
    probabilities = data.get('probabilities', {})
    for class_name, prob in probabilities.items():
        body += f"- {class_name}: {prob:.2%}\n"
    
    body_html = f"""
<html>
<body>
<h2>🔮 ML Prediction Event</h2>
<p><strong>Timestamp:</strong> {event.get('timestamp', 'N/A')}</p>
<p><strong>Model:</strong> {event.get('model', 'iris_classifier')} (v{event.get('model_version', 'N/A')})</p>

<h3>Prediction</h3>
<p style="font-size: 18px; color: #2e7d32;">
<strong>{data.get('predicted_class_name', 'N/A').capitalize()}</strong> ({data.get('confidence', 0):.1%} confidence)
</p>

<h3>Input Features</h3>
<ul>
<li>Sepal Length: {data.get('sepal_length', 'N/A')}</li>
<li>Sepal Width: {data.get('sepal_width', 'N/A')}</li>
<li>Petal Length: {data.get('petal_length', 'N/A')}</li>
<li>Petal Width: {data.get('petal_width', 'N/A')}</li>
</ul>

<h3>Class Probabilities</h3>
<ul>
"""
    
    for class_name, prob in probabilities.items():
        body_html += f"<li>{class_name.capitalize()}: {prob:.1%}</li>"
    
    body_html += """
</ul>
</body>
</html>
"""
    
    return subject, body, body_html


def format_drift_email(event):
    """Format drift alert for email."""
    data = event.get('data', {})
    drift_score = data.get('drift_score', 0)
    concept_drift = data.get('concept_drift', False)
    
    severity = "🔴 CRITICAL" if drift_score > 0.3 else "🟡 WARNING"
    
    subject = f"{severity}: Data Drift Detected (Score: {drift_score:.2f})"
    
    body = f"""
{severity} - Data Drift Alert

Timestamp: {event.get('timestamp', 'N/A')}
Service: {event.get('source', 'ml-service')}

Drift Score: {drift_score:.4f}
Concept Drift: {'Yes' if concept_drift else 'No'}
Drifted Features: {data.get('n_drifted_features', 0)}/{data.get('n_features', 4)}

Recommendation:
{"⚠️  Immediate action required! Consider retraining the model." if drift_score > 0.3 else "Monitor closely. Retraining may be needed soon."}

Current Samples: {data.get('current_samples', 'N/A')}
Reference Samples: {data.get('reference_samples', 'N/A')}
"""
    
    if 'drifted_features' in data:
        body += f"\nFeatures with Drift:\n"
        for feature in data.get('drifted_features', []):
            body += f"- {feature}\n"
    
    color = "#d32f2f" if drift_score > 0.3 else "#f57c00"
    
    body_html = f"""
<html>
<body style="font-family: Arial, sans-serif;">
<div style="padding: 20px; border-left: 5px solid {color}; background-color: #fff3e0;">
<h2 style="color: {color};">{severity} - Data Drift Alert</h2>
<p><strong>Timestamp:</strong> {event.get('timestamp', 'N/A')}</p>

<h3>Drift Metrics</h3>
<table style="width: 100%; border-collapse: collapse;">
<tr><td><strong>Drift Score:</strong></td><td style="font-size: 18px; color: {color};">{drift_score:.4f}</td></tr>
<tr><td><strong>Concept Drift:</strong></td><td>{'Yes' if concept_drift else 'No'}</td></tr>
<tr><td><strong>Drifted Features:</strong></td><td>{data.get('n_drifted_features', 0)}/{data.get('n_features', 4)}</td></tr>
</table>

<h3 style="color: {color};">⚠️  Recommendation</h3>
<p>{"Immediate action required! Consider retraining the model." if drift_score > 0.3 else "Monitor closely. Retraining may be needed soon."}</p>

<h3>Statistics</h3>
<ul>
<li>Current Samples: {data.get('current_samples', 'N/A')}</li>
<li>Reference Samples: {data.get('reference_samples', 'N/A')}</li>
</ul>
</div>
</body>
</html>
"""
    
    return subject, body, body_html


def format_dag_email(event):
    """Format DAG event for email."""
    data = event.get('data', {})
    dag_id = data.get('dag_id', 'unknown')
    status = data.get('status', 'unknown')
    
    emoji = "✅" if status == "success" else "❌" if status == "failed" else "🔵"
    
    subject = f"{emoji} Airflow DAG {status.upper()}: {dag_id}"
    
    body = f"""
Airflow DAG Event

Timestamp: {event.get('timestamp', 'N/A')}
DAG ID: {dag_id}
Status: {status.upper()}
Run ID: {data.get('run_id', 'N/A')}
Duration: {data.get('duration', 'N/A')}
"""
    
    if status == "failed":
        body += f"\nError: {data.get('error', 'No error details available')}\n"
    
    color = "#4caf50" if status == "success" else "#f44336" if status == "failed" else "#2196f3"
    
    body_html = f"""
<html>
<body style="font-family: Arial, sans-serif;">
<div style="padding: 20px; border-left: 5px solid {color};">
<h2 style="color: {color};">{emoji} Airflow DAG Event</h2>
<p><strong>DAG ID:</strong> {dag_id}</p>
<p><strong>Status:</strong> <span style="color: {color}; font-weight: bold;">{status.upper()}</span></p>
<p><strong>Run ID:</strong> {data.get('run_id', 'N/A')}</p>
<p><strong>Duration:</strong> {data.get('duration', 'N/A')}</p>
<p><strong>Timestamp:</strong> {event.get('timestamp', 'N/A')}</p>
"""
    
    if status == "failed":
        body_html += f"""
<h3 style="color: #f44336;">Error Details</h3>
<pre style="background-color: #ffebee; padding: 10px; border-radius: 5px;">
{data.get('error', 'No error details available')}
</pre>
"""
    
    body_html += """
</div>
</body>
</html>
"""
    
    return subject, body, body_html


def format_training_email(event):
    """Format training event for email."""
    data = event.get('data', {})
    
    subject = f"🎯 Model Training Complete: {data.get('model_name', 'iris_classifier')}"
    
    body = f"""
Model Training Event

Timestamp: {event.get('timestamp', 'N/A')}
Model: {data.get('model_name', 'iris_classifier')}
Experiment: {data.get('experiment_name', 'N/A')}
Run ID: {data.get('run_id', 'N/A')}

Metrics:
- Accuracy: {data.get('accuracy', 0):.4f}
- F1 Score (macro): {data.get('f1_macro', 0):.4f}
- Precision (macro): {data.get('precision_macro', 0):.4f}
- Recall (macro): {data.get('recall_macro', 0):.4f}

Model Version: {data.get('model_version', 'N/A')}
Promoted to Production: {data.get('promoted', False)}
"""
    
    body_html = f"""
<html>
<body style="font-family: Arial, sans-serif;">
<h2>🎯 Model Training Complete</h2>
<p><strong>Timestamp:</strong> {event.get('timestamp', 'N/A')}</p>
<p><strong>Model:</strong> {data.get('model_name', 'iris_classifier')}</p>
<p><strong>Experiment:</strong> {data.get('experiment_name', 'N/A')}</p>

<h3>Performance Metrics</h3>
<table style="width: 100%; border-collapse: collapse; border: 1px solid #ddd;">
<tr style="background-color: #f5f5f5;">
<th style="padding: 10px; text-align: left;">Metric</th>
<th style="padding: 10px; text-align: right;">Value</th>
</tr>
<tr><td style="padding: 10px;">Accuracy</td><td style="padding: 10px; text-align: right;">{data.get('accuracy', 0):.4f}</td></tr>
<tr><td style="padding: 10px;">F1 Score (macro)</td><td style="padding: 10px; text-align: right;">{data.get('f1_macro', 0):.4f}</td></tr>
<tr><td style="padding: 10px;">Precision (macro)</td><td style="padding: 10px; text-align: right;">{data.get('precision_macro', 0):.4f}</td></tr>
<tr><td style="padding: 10px;">Recall (macro)</td><td style="padding: 10px; text-align: right;">{data.get('recall_macro', 0):.4f}</td></tr>
</table>

<p><strong>Model Version:</strong> {data.get('model_version', 'N/A')}</p>
<p><strong>Promoted to Production:</strong> {'✅ Yes' if data.get('promoted', False) else '❌ No'}</p>
</body>
</html>
"""
    
    return subject, body, body_html


def process_message(message):
    """Process a Kafka message and send email if needed."""
    try:
        event = json.loads(message.value.decode('utf-8'))
        topic = message.topic
        
        logger.info(f"Received event from {topic}: {event.get('event_type', 'unknown')}")
        
        # Determine if we should send email for this event
        should_send = False
        
        if topic == "ml-predictions" and SEND_EMAIL_PREDICTIONS:
            should_send = True
            subject, body, body_html = format_prediction_email(event)
        
        elif topic == "drift-alerts" and SEND_EMAIL_DRIFT:
            should_send = True
            subject, body, body_html = format_drift_email(event)
        
        elif topic == "dag-events" and SEND_EMAIL_DAG:
            should_send = True
            subject, body, body_html = format_dag_email(event)
        
        elif topic == "training-events" and SEND_EMAIL_TRAINING:
            should_send = True
            subject, body, body_html = format_training_email(event)
        
        if should_send:
            send_email(subject, body, body_html)
        else:
            logger.info(f"Skipping email for {topic} (disabled in config)")
    
    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)


def main():
    """Main consumer loop."""
    logger.info("Starting MLOps Event Consumer")
    logger.info(f"Kafka servers: {KAFKA_BOOTSTRAP_SERVERS}")
    logger.info(f"Topics: {TOPICS}")
    logger.info(f"Email to: {EMAIL_TO or 'NOT CONFIGURED'}")
    
    # Create consumer
    consumer = KafkaConsumer(
        *TOPICS,
        bootstrap_servers=KAFKA_BOOTSTRAP_SERVERS,
        auto_offset_reset='latest',  # Start from latest messages
        enable_auto_commit=True,
        group_id='mlops-email-notifications',
        value_deserializer=lambda x: x
    )
    
    logger.info("Consumer started, waiting for messages...")
    
    try:
        for message in consumer:
            process_message(message)
    except KeyboardInterrupt:
        logger.info("Shutting down consumer...")
    finally:
        consumer.close()
        logger.info("Consumer closed")


if __name__ == "__main__":
    main()

