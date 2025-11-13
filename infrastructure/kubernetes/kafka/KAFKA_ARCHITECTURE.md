# Kafka Event Streaming Architecture

This document describes the event-driven architecture using Apache Kafka for MLOps observability and automation.

## Overview

The Kafka event streaming system enables real-time monitoring, alerting, and automation across the MLOps pipeline by decoupling event producers from consumers.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                         EVENT PRODUCERS                              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                       │
│  ┌──────────────┐        ┌──────────────┐      ┌──────────────┐   │
│  │  ML Service  │        │   Airflow    │      │   Training   │   │
│  │              │        │     DAGs     │      │   Pipeline   │   │
│  │ - Predictions│        │ - Success    │      │ - Completion │   │
│  │ - Drift Alerts│       │ - Failures   │      │ - Metrics    │   │
│  └──────┬───────┘        └──────┬───────┘      └──────┬───────┘   │
│         │                       │                      │            │
└─────────┼───────────────────────┼──────────────────────┼────────────┘
          │                       │                      │
          ▼                       ▼                      ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │                         KAFKA CLUSTER                              │
  │                                                                     │
  │  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────────┐ │
  │  │ ml-predictions  │  │   drift-alerts  │  │   dag-events     │ │
  │  │ (3 partitions)  │  │  (1 partition)  │  │  (2 partitions)  │ │
  │  └─────────────────┘  └─────────────────┘  └──────────────────┘ │
  │  ┌─────────────────┐                                              │
  │  │ training-events │                                              │
  │  │  (1 partition)  │                                              │
  │  └─────────────────┘                                              │
  │                                                                     │
  │  Managed by: Zookeeper                                             │
  └──────────────────────────────┬──────────────────────────────────┘
                                 │
                                 ▼
  ┌───────────────────────────────────────────────────────────────────┐
  │                         EVENT CONSUMERS                            │
  ├───────────────────────────────────────────────────────────────────┤
  │                                                                     │
  │  ┌──────────────────────────────────────────────────────────────┐ │
  │  │           Email Notification Consumer                         │ │
  │  │                                                                │ │
  │  │  Subscribes to all topics:                                    │ │
  │  │  ✉️  Drift Alerts     → Email (HIGH PRIORITY)                 │ │
  │  │  ✉️  DAG Events       → Email (MEDIUM PRIORITY)               │ │
  │  │  ✉️  Training Events  → Email (MEDIUM PRIORITY)               │ │
  │  │  📊 Predictions       → Log Only (Optional Email)             │ │
  │  └──────────────────────────────────────────────────────────────┘ │
  └───────────────────────────────────────────────────────────────────┘
```

## Event Topics

### 1. `ml-predictions` (3 partitions)
**Purpose:** Track individual prediction requests  
**Producer:** ML Service  
**Volume:** High (every prediction)  
**Retention:** 7 days

**Event Schema:**
```json
{
  "event_type": "prediction",
  "source": "ml-service",
  "model": "iris_classifier",
  "model_version": "2",
  "timestamp": "2024-11-12T10:30:00Z",
  "data": {
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2,
    "predicted_class": 0,
    "predicted_class_name": "setosa",
    "probabilities": {
      "setosa": 0.98,
      "versicolor": 0.01,
      "virginica": 0.01
    },
    "confidence": 0.98
  }
}
```

### 2. `drift-alerts` (1 partition)
**Purpose:** Alert on data and concept drift detection  
**Producer:** ML Service  
**Volume:** Low (only when drift detected)  
**Retention:** 30 days (longer for analysis)

**Event Schema:**
```json
{
  "event_type": "drift_alert",
  "source": "ml-service",
  "timestamp": "2024-11-12T14:00:00Z",
  "data": {
    "drift_score": 0.35,
    "concept_drift": true,
    "n_drifted_features": 2,
    "n_features": 4,
    "current_samples": 150,
    "reference_samples": 150,
    "drifted_features": ["sepal_length", "petal_width"]
  }
}
```

### 3. `dag-events` (2 partitions)
**Purpose:** Track Airflow DAG execution status  
**Producer:** Airflow (via callbacks)  
**Volume:** Medium (on DAG completion)  
**Retention:** 14 days

**Event Schema (Success):**
```json
{
  "event_type": "dag_completed",
  "source": "airflow",
  "timestamp": "2024-11-12T03:00:00Z",
  "data": {
    "dag_id": "data_ingestion",
    "run_id": "scheduled__2024-11-12T00:00:00+00:00",
    "status": "success",
    "execution_date": "2024-11-12T00:00:00Z",
    "start_date": "2024-11-12T02:55:00Z",
    "end_date": "2024-11-12T03:00:00Z",
    "duration": "0:05:00"
  }
}
```

**Event Schema (Failure):**
```json
{
  "event_type": "dag_failed",
  "source": "airflow",
  "timestamp": "2024-11-12T03:00:00Z",
  "data": {
    "dag_id": "model_retraining",
    "run_id": "manual__2024-11-12T02:30:00+00:00",
    "status": "failed",
    "execution_date": "2024-11-12T02:30:00Z",
    "start_date": "2024-11-12T02:30:00Z",
    "end_date": "2024-11-12T03:00:00Z",
    "error": "MLFlow connection timeout"
  }
}
```

### 4. `training-events` (1 partition)
**Purpose:** Track model training completion and metrics  
**Producer:** Airflow training DAG (via callback)  
**Volume:** Low (on model training)  
**Retention:** 90 days (historical metrics)

**Event Schema:**
```json
{
  "event_type": "training_completed",
  "source": "airflow",
  "timestamp": "2024-11-12T08:00:00Z",
  "data": {
    "model_name": "iris_classifier",
    "experiment_name": "iris_classification",
    "run_id": "abc123def456",
    "model_version": "3",
    "promoted": true,
    "accuracy": 0.9733,
    "f1_macro": 0.9722,
    "precision_macro": 0.9744,
    "recall_macro": 0.9733
  }
}
```

## Producers

### ML Service Producer
**Location:** `ml-service/app/kafka_producer.py`

```python
# Sends events on:
1. Every prediction (ml-predictions topic)
2. Drift detection (drift-alerts topic, threshold: 0.2)
```

**Configuration:**
- `KAFKA_BOOTSTRAP_SERVERS`: Kafka broker address (default: `kafka:9092`)
- `KAFKA_ENABLED`: Enable/disable Kafka (default: `true`)

### Airflow Producer
**Location:** `infrastructure/kubernetes/airflow/dags/kafka_callback.py`

```python
# Sends events on:
1. DAG success (dag-events topic)
2. DAG failure (dag-events topic)
3. Training completion (training-events topic)
```

**Usage in DAGs:**
```python
from kafka_callback import dag_success_callback, dag_failure_callback

default_args = {
    'owner': 'mlops',
    'on_success_callback': dag_success_callback,
    'on_failure_callback': dag_failure_callback,
}
```

## Consumers

### Email Notification Consumer
**Location:** `event-consumer/app/main.py`

**Features:**
- Subscribes to all 4 topics
- Formats events into human-readable emails (HTML + plain text)
- Configurable email sending per event type
- Graceful degradation if email not configured

**Configuration:**

| Variable | Description | Default |
|----------|-------------|---------|
| `KAFKA_BOOTSTRAP_SERVERS` | Kafka broker | `kafka:9092` |
| `KAFKA_ENABLED` | Enable Kafka | `true` |
| `SMTP_SERVER` | SMTP server | `smtp.gmail.com` |
| `SMTP_PORT` | SMTP port | `587` |
| `SMTP_USERNAME` | Email username | (required) |
| `SMTP_PASSWORD` | Email password | (required) |
| `EMAIL_TO` | Recipient | (required) |
| `EMAIL_FROM` | Sender | Same as username |
| `SEND_EMAIL_PREDICTIONS` | Email for predictions | `false` |
| `SEND_EMAIL_DRIFT` | Email for drift | `true` |
| `SEND_EMAIL_DAG` | Email for DAGs | `true` |
| `SEND_EMAIL_TRAINING` | Email for training | `true` |

**Email Formats:**

1. **Drift Alert Email** (High Priority 🔴)
   - Subject: `🔴 CRITICAL: Data Drift Detected (Score: 0.35)`
   - Includes: Drift score, concept drift flag, drifted features
   - Action: Recommendation to retrain model

2. **DAG Event Email**
   - Success: `✅ Airflow DAG SUCCESS: data_ingestion`
   - Failure: `❌ Airflow DAG FAILED: model_retraining`
   - Includes: DAG ID, run ID, duration, error (if failed)

3. **Training Event Email**
   - Subject: `🎯 Model Training Complete: iris_classifier`
   - Includes: Metrics table, model version, promotion status

4. **Prediction Email** (Optional, disabled by default)
   - Subject: `🔮 ML Prediction: Setosa`
   - Includes: Features, probabilities, confidence

## Deployment

### Kafka + Zookeeper
```bash
# Deploy Kafka cluster
helm upgrade --install kafka ./infrastructure/kubernetes/kafka

# Verify
kubectl get pods | grep kafka
kubectl logs -f kafka-<pod-id>
```

### Event Consumer
```bash
# Deploy consumer
helm upgrade --install event-consumer ./infrastructure/kubernetes/event-consumer \
    --set email.smtpUsername="your-email@gmail.com" \
    --set email.smtpPassword="your-app-password" \
    --set email.emailTo="your-email@gmail.com"

# Verify
kubectl logs -f event-consumer-<pod-id>
```

### Testing

1. **Generate a prediction** (triggers `ml-predictions`)
```bash
curl -X POST http://<ml-service-url>/predict \
  -H "Content-Type: application/json" \
  -d '{
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
  }'
```

2. **Check drift** (may trigger `drift-alerts`)
```bash
curl http://<ml-service-url>/drift/stats
```

3. **Trigger an Airflow DAG** (triggers `dag-events`)
```bash
kubectl exec -it airflow-webserver-<pod-id> -- \
  airflow dags trigger data_ingestion
```

## Monitoring

### Kafka Metrics
```bash
# Check topic lag
kubectl exec -it kafka-<pod-id> -- kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group mlops-email-notifications \
  --describe

# List topics
kubectl exec -it kafka-<pod-id> -- kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --list

# Check messages in topic
kubectl exec -it kafka-<pod-id> -- kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic drift-alerts \
  --from-beginning \
  --max-messages 10
```

### Consumer Logs
```bash
# Watch consumer logs
kubectl logs -f event-consumer-<pod-id>

# Check recent events
kubectl logs --tail=50 event-consumer-<pod-id>
```

## Extending the System

### Adding a New Consumer

1. Create a new consumer application
2. Subscribe to relevant topics
3. Implement your business logic (e.g., store in DB, trigger webhooks)
4. Deploy as a separate service with its own consumer group

Example use cases:
- **Slack notifications** - Similar to email, but Slack webhooks
- **Metrics aggregation** - Store events in TimescaleDB for analytics
- **Alerting system** - PagerDuty/Opsgenie integration for critical events
- **Audit logging** - Store all events for compliance
- **Model retraining trigger** - Automatically trigger retraining on drift

### Adding a New Topic

1. Add topic definition in `kafka/values.yaml`:
```yaml
topics:
  - name: model-performance
    partitions: 2
    replication: 1
```

2. Create producer in your service
3. Update consumers to subscribe if needed

### Adding a New Producer

1. Install `kafka-python` in your service
2. Use the producer pattern from `kafka_producer.py`
3. Send events with proper schema

## Best Practices

1. **Event Schema Versioning**
   - Include `event_type` in all events
   - Keep schemas backward compatible
   - Document schema changes

2. **Error Handling**
   - Producers should never block on Kafka failures
   - Use async sends with acknowledgments
   - Implement retry logic with backoff

3. **Consumer Groups**
   - Use meaningful consumer group IDs
   - One group per logical consumer application
   - Enable auto-commit for idempotent operations

4. **Topic Partitioning**
   - Partition by key for ordering guarantees
   - More partitions = more parallelism
   - Balance between throughput and complexity

5. **Monitoring**
   - Monitor consumer lag (# messages behind)
   - Track producer send failures
   - Alert on growing lag or connection issues

## Security Considerations

1. **Production Deployment:**
   - Enable TLS/SSL for Kafka connections
   - Use SASL authentication
   - Encrypt sensitive data in events
   - Use Kubernetes secrets for credentials

2. **Email Security:**
   - Use App Passwords, not account passwords
   - Store credentials in Kubernetes secrets
   - Limit email rate to prevent abuse
   - Sanitize user input in emails

3. **Network Policies:**
   - Restrict Kafka access to authorized pods only
   - Use NetworkPolicy to isolate Kafka
   - Limit external access

## Troubleshooting

### Producer Issues

**Events not being sent:**
```bash
# Check producer logs
kubectl logs ml-service-<pod-id> | grep -i kafka

# Verify Kafka connectivity
kubectl exec -it ml-service-<pod-id> -- nc -zv kafka 9092
```

**Kafka timeout:**
- Check Kafka is running: `kubectl get pods | grep kafka`
- Verify DNS resolution: `kubectl exec -it ml-service-<pod-id> -- nslookup kafka`
- Check network policies

### Consumer Issues

**No emails received:**
1. Check consumer logs: `kubectl logs event-consumer-<pod-id>`
2. Verify SMTP credentials are correct
3. Check Gmail App Password is valid
4. Ensure feature flags are enabled (e.g., `SEND_EMAIL_DRIFT=true`)

**Consumer lag increasing:**
- Scale consumer replicas: `kubectl scale deployment event-consumer --replicas=3`
- Check consumer processing time
- Optimize email sending (batch, async)

### Kafka Issues

**Zookeeper not ready:**
```bash
kubectl logs kafka-zookeeper-<pod-id>
```

**Kafka pod CrashLoopBackOff with 'port is deprecated' message:**
This happens because Kubernetes automatically injects a `KAFKA_PORT` environment variable for the `kafka` Service, and Confluent's startup script exits if legacy vars like `KAFKA_PORT` are set. The chart unsets these to avoid the conflict.

Fix/verify:
```bash
# Ensure env vars are cleared in the kafka container
kubectl get deploy kafka -o yaml | rg -n "KAFKA_PORT|KAFKA_ADVERTISED_PORT|KAFKA_HOST|KAFKA_ADVERTISED_HOST"

# If needed, temporarily override
kubectl set env deploy/kafka KAFKA_PORT= KAFKA_ADVERTISED_PORT= KAFKA_HOST= KAFKA_ADVERTISED_HOST=
```

**Topics not created:**
```bash
kubectl exec -it kafka-<pod-id> -- kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic drift-alerts \
  --partitions 1 \
  --replication-factor 1
```

## Future Enhancements

1. **Stream Processing**
   - Add Kafka Streams for real-time aggregations
   - Compute prediction statistics over windows
   - Detect anomaly patterns

2. **Dead Letter Queue**
   - Handle failed messages gracefully
   - Retry with exponential backoff
   - Store permanently failed messages

3. **Schema Registry**
   - Enforce event schemas with Confluent Schema Registry
   - Version schemas automatically
   - Validate events before sending

4. **Multi-Region**
   - Mirror topics across regions
   - Disaster recovery setup
   - Global event distribution

## Resources

- [Apache Kafka Documentation](https://kafka.apache.org/documentation/)
- [kafka-python Library](https://kafka-python.readthedocs.io/)
- [Confluent Kafka Best Practices](https://www.confluent.io/blog/kafka-best-practices/)
- [Gmail App Passwords](https://support.google.com/accounts/answer/185833)
