# Kafka Event Streaming - Quick Start Guide

This guide helps you quickly set up and test the Kafka event streaming system.

## Prerequisites

- Kubernetes cluster running
- ML Service, Airflow, and other services deployed
- Gmail account for email notifications (optional but recommended)

## Step 1: Set Up Gmail App Password (Optional but Recommended)

1. Go to your Google Account: https://myaccount.google.com/security
2. Enable 2-Step Verification if not already enabled
3. Go to App Passwords: https://myaccount.google.com/apppasswords
4. Select "Mail" and "Other (Custom name)"
5. Enter "MLOps Kafka Notifications" as the name
6. Click "Generate"
7. Copy the 16-character password (format: `xxxx xxxx xxxx xxxx`)

## Step 2: Add GitHub Secrets

Add these secrets to your GitHub repository (Settings → Secrets → Actions):

```
SMTP_USERNAME: your-email@gmail.com
SMTP_PASSWORD: your-16-character-app-password (from Step 1, no spaces)
EMAIL_TO: your-email@gmail.com
EMAIL_FROM: your-email@gmail.com
```

**Note:** The system works without email configuration - events will still be logged, just not emailed.

## Step 3: Deploy via CI/CD

Push your changes to trigger the GitHub Actions workflow:

```bash
git push origin main
```

The workflow will automatically:
1. Build the event-consumer Docker image
2. Deploy Kafka + Zookeeper
3. Deploy the event-consumer with your email configuration

## Step 4: Verify Deployment

```bash
# Check Kafka pods
kubectl get pods | grep kafka
# Should see: kafka-<hash> and kafka-zookeeper-<hash>

# Check event-consumer
kubectl get pods | grep event-consumer
# Should see: event-consumer-<hash>

# View consumer logs
kubectl logs -f $(kubectl get pods | grep event-consumer | awk '{print $1}')
```

Expected output in consumer logs:
```
INFO - Starting MLOps Event Consumer
INFO - Kafka servers: kafka:9092
INFO - Topics: ['ml-predictions', 'drift-alerts', 'dag-events', 'training-events']
INFO - Email to: your-email@gmail.com
INFO - Consumer started, waiting for messages...
```

## Step 5: Test the System

### Test 1: Generate a Prediction Event

```bash
# Port-forward ML service
kubectl port-forward svc/ml-service 8082:8080

# Send prediction request
curl -X POST http://localhost:8082/predict \
  -H "Content-Type: application/json" \
  -d '{
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
  }'
```

**Expected Result:**
- Event logged in consumer logs
- No email (predictions disabled by default)
- To enable: Set `SEND_EMAIL_PREDICTIONS=true` in values.yaml

### Test 2: Trigger Drift Detection

```bash
# Send multiple predictions with varying data
for i in {1..100}; do
  curl -X POST http://localhost:8082/predict \
    -H "Content-Type: application/json" \
    -d '{
      "sepal_length": '$((RANDOM % 10))'.0,
      "sepal_width": '$((RANDOM % 10))'.0,
      "petal_length": '$((RANDOM % 10))'.0,
      "petal_width": '$((RANDOM % 10))'.0
    }'
  sleep 0.1
done

# Check drift stats
curl http://localhost:8082/drift/stats
```

**Expected Result:**
- If drift detected (score > 0.2), you'll receive an email:
  - Subject: "🔴 CRITICAL: Data Drift Detected (Score: X.XX)"
  - Details: Drift score, drifted features, recommendations

### Test 3: Trigger Airflow DAG

```bash
# Port-forward Airflow
kubectl port-forward svc/airflow-webserver 8081:8080

# Trigger DAG via UI at http://localhost:8081
# Or via CLI:
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
  airflow dags trigger data_ingestion
```

**Expected Result:**
- When DAG completes, you'll receive an email:
  - Success: "✅ Airflow DAG SUCCESS: data_ingestion"
  - Failure: "❌ Airflow DAG FAILED: data_ingestion" with error details

## Troubleshooting

### No Emails Received

1. **Check consumer logs:**
   ```bash
   kubectl logs -f $(kubectl get pods | grep event-consumer | awk '{print $1}')
   ```
   
   Look for:
   - "Email sent: [subject]" (success)
   - "Failed to send email: [error]" (problem with SMTP)
   - "Email not configured. Skipping email send." (credentials missing)

2. **Verify SMTP credentials:**
   ```bash
   kubectl get secret event-consumer-email-secret -o yaml
   ```
   
   Decode values:
   ```bash
   kubectl get secret event-consumer-email-secret -o jsonpath="{.data.smtp-username}" | base64 -d
   ```

3. **Test Gmail App Password:**
   - Make sure you used the App Password, not your regular password
   - App Password should be 16 characters with no spaces
   - Check that 2-Step Verification is enabled on your Google account

4. **Check Gmail security:**
   - Sometimes Gmail blocks sign-ins from "less secure apps"
   - Go to https://myaccount.google.com/lesssecureapps (deprecated, use App Passwords instead)

### Events Not Being Produced

1. **Check Kafka is running:**
   ```bash
   kubectl get pods | grep kafka
   kubectl logs $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}')
   ```

2. **Check ML Service Kafka producer:**
   ```bash
   kubectl logs $(kubectl get pods | grep ml-service | awk '{print $1}') | grep -i kafka
   ```
   
   Should see: "Kafka producer initialized: kafka:9092"

3. **Manually check Kafka topics:**
   ```bash
   kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
     kafka-topics.sh --bootstrap-server localhost:9092 --list
   ```
   
   Should see: ml-predictions, drift-alerts, dag-events, training-events

### Consumer Lag

If consumer is falling behind:

```bash
# Check consumer group lag
kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
  kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group mlops-email-notifications \
  --describe
```

## Customization

### Disable Specific Emails

Edit `infrastructure/kubernetes/event-consumer/values.yaml`:

```yaml
email:
  sendPredictions: "false"  # Individual predictions (default: false)
  sendDrift: "true"          # Drift alerts (default: true)
  sendDagEvents: "true"      # Airflow DAG events (default: true)
  sendTraining: "true"       # Training completion (default: true)
```

Redeploy:
```bash
helm upgrade event-consumer ./infrastructure/kubernetes/event-consumer
```

### Change Email Server

For non-Gmail SMTP:

```yaml
email:
  smtpServer: "smtp.yourdomain.com"
  smtpPort: "587"
```

### Add More Consumers

Want Slack notifications instead of email? Create a new consumer:

1. Copy `event-consumer/` to `slack-consumer/`
2. Replace email logic with Slack webhook calls
3. Create Helm chart
4. Deploy with a different consumer group ID

## Monitoring

### Real-Time Event Stream

Watch events in real-time:

```bash
# Watch all predictions
kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
  kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic ml-predictions \
  --from-beginning

# Watch drift alerts only
kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
  kafka-console-consumer.sh \
  --bootstrap-server localhost:9092 \
  --topic drift-alerts \
  --from-beginning
```

### Consumer Health

```bash
# Check consumer is connected
kubectl logs $(kubectl get pods | grep event-consumer | awk '{print $1}') --tail=20

# Expected: "Consumer started, waiting for messages..."
# If not, check Kafka connectivity
```

## Next Steps

- **Read the full architecture:** [KAFKA_ARCHITECTURE.md](KAFKA_ARCHITECTURE.md)
- **Add more consumers:** Create new services for Slack, PagerDuty, etc.
- **Analyze events:** Export to TimescaleDB for analytics
- **Set up alerting:** Integrate with monitoring systems
- **Stream processing:** Use Kafka Streams for aggregations

## Email Examples

### Drift Alert Email

```
Subject: 🔴 CRITICAL: Data Drift Detected (Score: 0.35)

⚠️ Data Drift Alert

Timestamp: 2024-11-12T14:00:00Z
Service: ml-service

Drift Score: 0.3500
Concept Drift: Yes
Drifted Features: 2/4

⚠️ Recommendation
Immediate action required! Consider retraining the model.

Features with Drift:
- sepal_length
- petal_width
```

### Training Complete Email

```
Subject: 🎯 Model Training Complete: iris_classifier

Model Training Event

Timestamp: 2024-11-12T08:00:00Z
Model: iris_classifier
Experiment: iris_classification

Performance Metrics:
┌─────────────────────┬────────┐
│ Metric              │ Value  │
├─────────────────────┼────────┤
│ Accuracy            │ 0.9733 │
│ F1 Score (macro)    │ 0.9722 │
│ Precision (macro)   │ 0.9744 │
│ Recall (macro)      │ 0.9733 │
└─────────────────────┴────────┘

Model Version: 3
Promoted to Production: ✅ Yes
```

## Support

For issues or questions:
1. Check consumer logs: `kubectl logs -f event-consumer-<pod-id>`
2. Check Kafka logs: `kubectl logs -f kafka-<pod-id>`
3. Review full architecture: [KAFKA_ARCHITECTURE.md](KAFKA_ARCHITECTURE.md)
4. Test connectivity: Ensure all services can reach `kafka:9092`

Happy streaming! 🚀

