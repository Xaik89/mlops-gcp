# Grafana Dashboards

This directory contains Grafana dashboards for monitoring the MLOps pipelines.

## Available Dashboards

### 1. MLOps - Vision Pipeline (Triton + Backend)
**File**: `mlops-dashboard.json`

Monitors the YOLOv8 computer vision pipeline:
- **Backend Service**: Request rates, latency, errors
- **Triton Inference Server**: Inference duration, model health
- **Resource Usage**: CPU, memory, network
- **Error Tracking**: Triton connection errors, failed requests

**Key Metrics**:
- `backend_requests_total`
- `backend_request_duration_seconds`
- `backend_inference_duration_seconds`
- `backend_triton_errors_total`

---

### 2. MLOps - Tabular ML Pipeline
**File**: `ml-pipeline-dashboard.json`

Monitors the Iris classification ML pipeline:

#### ML Service Metrics
- **Request Performance**: Success rate, latency (p50/p95/p99)
- **Predictions**: Distribution by class (setosa, versicolor, virginica)
- **Health**: Service status, error rate
- **Daily Stats**: Total predictions in 24 hours

#### Drift Monitoring
- **Data Drift Score**: 0-1 gauge with thresholds
  - Green (0-0.1): No drift
  - Yellow (0.1-0.3): Warning
  - Red (>0.3): Drift detected
- **Concept Drift**: Binary indicator (Yes/No)

#### Resource Usage
- **CPU Usage**: Per-pod utilization
- **Memory Usage**: Working set per pod

#### Service Health
- **ML Service**: Up/Down status
- **MLFlow**: Up/Down status
- **Airflow**: Up/Down status

**Key Metrics**:
- `ml_service_requests_total`
- `ml_service_request_duration_seconds`
- `ml_service_prediction_duration_seconds`
- `ml_service_predictions_total`
- `ml_service_drift_score`
- `ml_service_concept_drift`

---

## Accessing Dashboards

### 1. Port-Forward Grafana

```bash
kubectl port-forward --namespace monitoring svc/monitoring-grafana 3000:80
```

### 2. Get Admin Password

```bash
kubectl get secret --namespace monitoring monitoring-grafana \
  -o jsonpath="{.data.admin-password}" | base64 --decode
echo
```

### 3. Open Grafana

Navigate to: http://localhost:3000

- **Username**: `admin`
- **Password**: (from step 2)

### 4. View Dashboards

Go to: **Dashboards** → **Browse**

You'll see:
- MLOps - Vision Pipeline (Triton + Backend)
- MLOps - Tabular ML Pipeline

---

## Dashboard Panels

### Vision Pipeline Dashboard

1. **Backend Request Rate** - Requests per second
2. **Backend Latency** - Response time percentiles
3. **Inference Duration** - Model prediction time
4. **Triton Errors** - Connection and inference errors
5. **Request Status** - Success vs error distribution
6. **Resource Usage** - CPU and memory graphs

### ML Pipeline Dashboard

| Row | Panels |
|-----|--------|
| **1** | Request Rate (Success), Response Time (p99) |
| **2** | Prediction Latency (p50/p95/p99), Predictions by Class |
| **3** | Error Rate, Health Status, Total Predictions (24h), Data Drift Score, Concept Drift |
| **4** | CPU Usage, Memory Usage |
| **5** | MLFlow Status, Airflow Status, ML Service Status |

---

## Metric Collection

### How Metrics Are Collected

1. **ServiceMonitors**: Configured in Helm charts
   - `backend/templates/servicemonitor.yaml`
   - `ml-service/templates/servicemonitor.yaml`

2. **Prometheus Scraping**: Every 30 seconds
   - Target: `/metrics` endpoint on each service
   - Port: Defined in service configuration

3. **Metric Exposure**:
   ```python
   from prometheus_client import Counter, Histogram, Gauge, generate_latest
   
   @app.get("/metrics")
   async def metrics():
       return Response(content=generate_latest(), 
                      media_type=CONTENT_TYPE_LATEST)
   ```

### Adding New Metrics

1. **Define metric in service**:
   ```python
   from prometheus_client import Counter
   
   MY_METRIC = Counter('my_metric_total', 'Description', ['label1', 'label2'])
   
   # Increment it
   MY_METRIC.labels(label1='value1', label2='value2').inc()
   ```

2. **Update dashboard**:
   - Edit JSON file
   - Add new panel with PromQL query
   - Commit and redeploy

3. **Redeploy monitoring**:
   ```bash
   helm upgrade monitoring ./infrastructure/kubernetes/monitoring \
     --namespace monitoring
   ```

---

## Alerting

### Setting Up Alerts

1. **In Grafana UI**:
   - Open a panel
   - Click **Alert** tab
   - Define conditions
   - Set notification channels

2. **Example Alert Rules**:

```yaml
# High Drift Score
ALERT DataDriftHigh
  IF ml_service_drift_score > 0.3
  FOR 5m
  ANNOTATIONS {
    summary = "Data drift detected",
    description = "Drift score {{ $value }} exceeds threshold"
  }

# Service Down
ALERT ServiceDown
  IF up{job="ml-service"} == 0
  FOR 1m
  ANNOTATIONS {
    summary = "ML Service is down",
    description = "ML Service has been down for 1 minute"
  }

# High Error Rate
ALERT HighErrorRate
  IF rate(ml_service_requests_total{status!="200"}[5m]) > 0.05
  FOR 5m
  ANNOTATIONS {
    summary = "High error rate detected",
    description = "Error rate {{ $value }} exceeds 5%"
  }
```

### Notification Channels

Configure in Grafana:
- **Slack**: Webhook URL
- **Email**: SMTP settings
- **PagerDuty**: Integration key
- **Webhook**: Custom HTTP endpoint

---

## Troubleshooting

### Dashboard Not Showing

1. Check ConfigMap exists:
   ```bash
   kubectl get configmap -n monitoring | grep dashboard
   ```

2. Check Grafana logs:
   ```bash
   kubectl logs -n monitoring deployment/monitoring-grafana
   ```

3. Verify label on ConfigMap:
   ```bash
   kubectl get configmap -n monitoring -l grafana_dashboard=1
   ```

### No Data in Panels

1. Check ServiceMonitor exists:
   ```bash
   kubectl get servicemonitor
   ```

2. Verify Prometheus is scraping:
   ```bash
   # Port-forward Prometheus
   kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090
   
   # Check targets: http://localhost:9090/targets
   ```

3. Verify metrics are exposed:
   ```bash
   kubectl port-forward svc/ml-service 8080:8080
   curl http://localhost:8080/metrics
   ```

### Metrics Missing

1. Check if service is exposing `/metrics`:
   ```bash
   kubectl exec -it deployment/ml-service -- curl localhost:8080/metrics
   ```

2. Verify Prometheus scrape config:
   ```bash
   kubectl get servicemonitor ml-service -o yaml
   ```

---

## Customization

### Editing Dashboards

1. **Via Grafana UI** (recommended for testing):
   - Make changes in UI
   - Export JSON
   - Save to file
   - Commit to Git

2. **Via JSON** (for version control):
   - Edit `ml-pipeline-dashboard.json`
   - Update ConfigMap template
   - Redeploy monitoring Helm chart

### Dashboard Variables

Add templating variables for filtering:

```json
"templating": {
  "list": [
    {
      "name": "namespace",
      "type": "query",
      "query": "label_values(up, namespace)",
      "refresh": 1
    }
  ]
}
```

### Panel Queries

PromQL examples:

```promql
# Request rate by endpoint
rate(ml_service_requests_total[5m])

# Average latency
rate(ml_service_request_duration_seconds_sum[5m]) 
  / rate(ml_service_request_duration_seconds_count[5m])

# Error percentage
(rate(ml_service_requests_total{status!="200"}[5m]) 
  / rate(ml_service_requests_total[5m])) * 100

# Predictions per class
increase(ml_service_predictions_total[1h])
```

---

## Best Practices

1. **Metric Naming**: Follow Prometheus conventions
   - Use `_total` suffix for counters
   - Use `_seconds` for durations
   - Use descriptive names

2. **Label Cardinality**: Keep labels low cardinality
   - ✅ Good: `status`, `method`, `endpoint`
   - ❌ Bad: `user_id`, `request_id`

3. **Dashboard Organization**:
   - Group related panels in rows
   - Use consistent color schemes
   - Add descriptions to panels

4. **Performance**:
   - Use recording rules for expensive queries
   - Set appropriate refresh intervals
   - Limit time ranges for heavy queries

---

## Resources

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [PromQL Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Grafana Dashboard Best Practices](https://grafana.com/docs/grafana/latest/best-practices/best-practices-for-creating-dashboards/)

