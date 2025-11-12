# Troubleshooting Guide

Common issues and solutions for the MLOps platform.

## 🔴 Issue: Services Not Running (Pending Pods)

### Symptoms
```bash
make check-dashboards
# Shows: ❌ Airflow is NOT running
# Shows: ❌ ML Service is NOT running
```

### Diagnosis
```bash
make check-resources
# or
kubectl describe node | grep -A 5 "Allocated resources:"
```

If you see **CPU: 98%** or **Memory: 90%+**, your cluster is out of resources.

### Root Cause
The cluster has insufficient CPU/memory to schedule new pods. Common in development environments with:
- Single-node clusters
- Small instance types (e2-standard-4 or smaller)
- Many services running simultaneously

### Solutions

#### Option 1: Interactive Fix (Recommended)
```bash
make fix-cluster
```

This will guide you through 4 options:
1. **Minimal** - Keep only Backend, Grafana, Prometheus
2. **ML Pipeline Only** - MLFlow + Airflow + ML Service + Monitoring
3. **Full Stack** - All services with reduced CPU requests
4. **Scale Up** - Add another node (costs money)

#### Option 2: Reduce Resource Requests
```bash
make reduce-resources
```

This automatically reduces CPU/memory requests for all services.

#### Option 3: Manual Service Selection

Delete services you don't need right now:

```bash
# Remove Kafka event streaming
helm uninstall kafka
helm uninstall event-consumer

# Remove Evidently UI (can still use reports locally)
helm uninstall evidently-ui

# Check freed resources
make check-resources
```

Then wait for pending pods to schedule:
```bash
watch kubectl get pods
```

#### Option 4: Scale Up Cluster

Add more nodes (increases costs):

```bash
cd infrastructure/gcp

# Edit terraform.tfvars or use env var
export TF_VAR_node_count=2  # or more

terraform apply

# Wait for new node
kubectl get nodes
```

---

## 🔴 Issue: MLFlow Crashing (CrashLoopBackOff)

### Symptoms
```bash
kubectl get pods | grep mlflow
# mlflow-xxx   0/1   CrashLoopBackOff
```

### Diagnosis
```bash
kubectl logs $(kubectl get pods | grep mlflow | awk '{print $1}')
# Shows: ModuleNotFoundError: No module named 'psycopg2'
```

### Root Cause
The default MLFlow Docker image (`ghcr.io/mlflow/mlflow:v2.9.2`) doesn't include the PostgreSQL driver (`psycopg2`).

### Solution

#### Quick Fix
```bash
make fix-mlflow
```

This will:
1. Delete the broken MLFlow deployment
2. Redeploy with a Python base image
3. Install mlflow + psycopg2-binary + google-cloud-storage
4. Start the MLFlow server

#### Permanent Fix (For CI/CD)

Build and push a custom MLFlow image:

```bash
# Build custom MLFlow image with psycopg2
cd mlflow-server
docker build -t YOUR_REGISTRY/mlflow-server:latest .
docker push YOUR_REGISTRY/mlflow-server:latest

# Update values.yaml
helm upgrade mlflow ./infrastructure/kubernetes/mlflow \
    --set image.repository=YOUR_REGISTRY/mlflow-server \
    --set image.tag=latest
```

Or update GitHub Actions to build this image.

---

## ⚠️ Issue: Port-Forward Fails

### Symptoms
```bash
make port-forward-all
# Error: port 3000 already in use
```

### Solution

#### Stop All Port-Forwards
```bash
make stop-port-forward
```

#### Or Kill Specific Port
```bash
# Find process using the port
lsof -ti:3000

# Kill it
lsof -ti:3000 | xargs kill -9

# Then restart
make port-forward-all
```

---

## ⚠️ Issue: Grafana Password Not Working

### Solution

```bash
make get-grafana-password
```

Copy the password and use:
- Username: `admin`
- Password: (output from command)

If still doesn't work, reset it:

```bash
kubectl delete secret -n monitoring monitoring-grafana
helm upgrade monitoring ./infrastructure/kubernetes/monitoring -n monitoring
make get-grafana-password
```

---

## ⚠️ Issue: Airflow DAGs Not Showing

### Symptoms
Airflow UI is empty or DAGs don't appear.

### Diagnosis
```bash
make logs-airflow
# Check for errors
```

### Solutions

#### 1. Check DAG Files Are Mounted
```bash
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- ls /opt/airflow/dags
```

Should show:
- `data_ingestion_dag.py`
- `retraining_dag.py`
- `kafka_callback.py`

#### 2. Check for DAG Errors
```bash
kubectl exec -it $(kubectl get pods | grep airflow-scheduler | awk '{print $1}') -- \
    airflow dags list-import-errors
```

#### 3. Restart Airflow
```bash
kubectl rollout restart deployment airflow-scheduler
kubectl rollout restart deployment airflow-webserver
```

---

## ⚠️ Issue: No Email Notifications

### Diagnosis
```bash
make logs-event-consumer
```

### Solutions

#### 1. Check SMTP Credentials
```bash
kubectl get secret event-consumer-email-secret -o yaml
```

Verify secrets are set:
```bash
kubectl get secret event-consumer-email-secret \
    -o jsonpath="{.data.smtp-username}" | base64 -d
```

#### 2. Verify Gmail App Password

- Must use App Password, NOT regular password
- Generate at: https://myaccount.google.com/apppasswords
- Requires 2-Step Verification enabled

#### 3. Test SMTP Connection

```bash
kubectl exec -it $(kubectl get pods | grep event-consumer | awk '{print $1}') -- \
    python3 -c "
import smtplib
server = smtplib.SMTP('smtp.gmail.com', 587)
server.starttls()
print('Connection successful!')
"
```

#### 4. Check Feature Flags

```bash
kubectl get deployment event-consumer -o yaml | grep SEND_EMAIL
```

Ensure drift and DAG events are enabled:
- `SEND_EMAIL_DRIFT=true`
- `SEND_EMAIL_DAG=true`

---

## ⚠️ Issue: Kafka Not Working

### Symptoms
Events not being sent, consumer not receiving messages.

### Diagnosis
```bash
kubectl get pods | grep kafka
kubectl logs $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}')
```

### Solutions

#### 1. Check Zookeeper
```bash
kubectl logs $(kubectl get pods | grep zookeeper | awk '{print $1}')
```

Zookeeper must be running first.

#### 2. Check Topics
```bash
kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
    kafka-topics.sh --bootstrap-server localhost:9092 --list
```

Should show: ml-predictions, drift-alerts, dag-events, training-events

#### 3. Check Consumer Group
```bash
kubectl exec -it $(kubectl get pods | grep kafka | grep -v zookeeper | awk '{print $1}') -- \
    kafka-consumer-groups.sh \
    --bootstrap-server localhost:9092 \
    --group mlops-email-notifications \
    --describe
```

---

## 🔍 General Debugging Commands

### Check All Services
```bash
make check-dashboards
make check-pods
make list-services
```

### Check Resource Usage
```bash
make check-resources
kubectl top nodes
kubectl top pods
```

### View Logs
```bash
make logs-backend
make logs-ml-service
make logs-airflow
make logs-event-consumer

# Or specific pod
kubectl logs -f POD_NAME
kubectl logs -f POD_NAME --previous  # Previous crash
```

### Describe Resources
```bash
kubectl describe pod POD_NAME
kubectl describe deployment DEPLOYMENT_NAME
kubectl describe service SERVICE_NAME
```

### Check Events
```bash
kubectl get events --sort-by='.lastTimestamp'
```

### Restart Services
```bash
kubectl rollout restart deployment DEPLOYMENT_NAME
```

---

## 💡 Pro Tips

### 1. Monitor Resource Usage Continuously
```bash
watch -n 2 'kubectl top nodes && echo "" && kubectl top pods'
```

### 2. Check Pending Pods Automatically
```bash
watch -n 5 'kubectl get pods | grep Pending'
```

### 3. Quick Health Check Script
```bash
# Add to ~/.bashrc or ~/.zshrc
alias mlops-health='cd /path/to/mlops-ex && make check-dashboards && make check-resources'
```

### 4. Auto-Restart Failed Pods
Kubernetes does this automatically, but you can force it:
```bash
kubectl get pods | grep -E 'Error|CrashLoopBackOff' | awk '{print $1}' | xargs kubectl delete pod
```

---

## 🆘 Still Having Issues?

1. **Check logs**: `kubectl logs POD_NAME`
2. **Check events**: `kubectl get events --sort-by='.lastTimestamp'`
3. **Check resources**: `make check-resources`
4. **Restart service**: `kubectl rollout restart deployment NAME`
5. **Full restart**: Delete and redeploy with Helm

### Get Help
```bash
# Show all available commands
make help

# Check system status
make check-dashboards
make check-pods
make check-resources
```

### Nuclear Option (Full Reset)
```bash
# WARNING: This deletes everything!
helm list | awk '{print $1}' | tail -n +2 | xargs -I {} helm uninstall {}

# Then redeploy
cd infrastructure/gcp
terraform apply
# Follow deployment steps in README.md
```

---

## 📚 Related Documentation

- [Dashboard Quick Start](DASHBOARD_QUICK_START.md) - Access dashboards easily
- [Kafka Architecture](infrastructure/kubernetes/kafka/KAFKA_ARCHITECTURE.md) - Event streaming details
- [ML Pipeline README](ml-pipeline/README.md) - ML pipeline specifics
- [Main README](README.md) - Complete system documentation

