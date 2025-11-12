# Dashboard Quick Start Guide

This guide shows you how to quickly access all MLOps dashboards using the provided Makefile.

## 🚀 Quick Start (One Command)

```bash
# 1. Check if all services are running
make check-dashboards

# 2. Start all dashboards at once (in background)
make port-forward-all

# 3. Access your dashboards (see URLs below)
```

That's it! All dashboards are now accessible.

## 📊 Dashboard URLs

After running `make port-forward-all`, access these URLs:

| Dashboard | URL | Credentials | Purpose |
|-----------|-----|-------------|---------|
| 📊 **Grafana** | http://localhost:3000 | admin / `make get-grafana-password` | Operations monitoring |
| 🧪 **MLFlow** | http://localhost:5000 | None | Experiment tracking |
| 🔄 **Airflow** | http://localhost:8081 | admin / admin | Workflow orchestration |
| 📈 **Evidently** | http://localhost:8001 | None | Drift analysis |
| 🔍 **Prometheus** | http://localhost:9090 | None | Raw metrics |
| 🖼️  **Backend** | http://localhost:8080 | None | YOLOv8 API |
| 🌸 **ML Service** | http://localhost:8082 | None | Iris API |

## 🛠️ Available Commands

### Dashboard Management

```bash
make help                    # Show all available commands
make check-dashboards        # Check which services are running
make port-forward-all        # Start all dashboards (background)
make stop-port-forward       # Stop all port-forwarding
make dashboard-urls          # Show all URLs and credentials
```

### Individual Port-Forwarding

If you only need specific dashboards:

```bash
make port-forward-grafana       # Grafana only
make port-forward-mlflow        # MLFlow only
make port-forward-airflow       # Airflow only
make port-forward-evidently     # Evidently only
make port-forward-prometheus    # Prometheus only
make port-forward-backend       # Backend API only
make port-forward-ml-service    # ML Service API only
```

### Service Management

```bash
make list-services           # List all Kubernetes services
make check-pods             # Check status of all pods
make get-grafana-password   # Get Grafana admin password
```

### Logs and Debugging

```bash
make logs-backend           # Tail Backend logs
make logs-ml-service        # Tail ML Service logs
make logs-airflow           # Tail Airflow webserver logs
make logs-event-consumer    # Tail Event Consumer logs
```

### Testing

```bash
make test-backend           # Test Backend health endpoint
make test-ml-service        # Test ML Service health endpoint
make test-prediction        # Test ML Service prediction
```

## 📋 Common Workflows

### Workflow 1: Daily Monitoring

```bash
# Start all dashboards
make port-forward-all

# Open Grafana for monitoring
open http://localhost:3000

# Keep it running in background
# When done, stop everything:
make stop-port-forward
```

### Workflow 2: Model Training

```bash
# Start Airflow and MLFlow
make port-forward-airflow
# In another terminal:
make port-forward-mlflow

# Trigger training in Airflow UI (http://localhost:8081)
# Monitor experiments in MLFlow UI (http://localhost:5000)
```

### Workflow 3: Investigating Drift

```bash
# Start Grafana and Evidently
make port-forward-grafana
# In another terminal:
make port-forward-evidently

# 1. Check alert in Grafana (http://localhost:3000)
# 2. Investigate details in Evidently (http://localhost:8001)
# 3. Trigger retraining if needed
```

### Workflow 4: Testing ML Service

```bash
# Start ML Service
make port-forward-ml-service

# Test health
make test-ml-service

# Test prediction
make test-prediction

# Or manually:
curl -X POST http://localhost:8082/predict \
  -H "Content-Type: application/json" \
  -d '{
    "sepal_length": 5.1,
    "sepal_width": 3.5,
    "petal_length": 1.4,
    "petal_width": 0.2
  }'
```

## 🔧 Troubleshooting

### Services Not Running

If `make check-dashboards` shows services are not running:

```bash
# Check pod status
make check-pods

# Check if deployments exist
kubectl get deployments

# Check recent errors
make logs-ml-service  # or other service
```

### Port Already in Use

If you get "port already in use" errors:

```bash
# Stop all existing port-forwards
make stop-port-forward

# Or manually kill specific process
lsof -ti:3000 | xargs kill -9  # Replace 3000 with your port

# Then restart
make port-forward-all
```

### Services Not Deployed

If services don't exist in Kubernetes:

```bash
# Check what's deployed
kubectl get all

# Deploy missing services (see main README.md for deployment instructions)
# Then run:
make check-dashboards
```

### Grafana Password Not Working

```bash
# Get the current password
make get-grafana-password

# Copy and paste into Grafana login at http://localhost:3000
# Username: admin
```

## 💡 Pro Tips

1. **Background Mode**: `make port-forward-all` runs in background, so you can keep using your terminal

2. **Multiple Terminals**: For individual services, run each in a separate terminal:
   ```bash
   # Terminal 1
   make port-forward-grafana
   
   # Terminal 2  
   make port-forward-mlflow
   
   # Terminal 3
   make port-forward-airflow
   ```

3. **Check Status**: Before starting, always run `make check-dashboards` to see what's available

4. **Clean Shutdown**: Always use `make stop-port-forward` to cleanly stop all port-forwards

5. **Persistent Sessions**: Want dashboards always available? Add to your shell startup:
   ```bash
   # In ~/.bashrc or ~/.zshrc
   alias mlops-dashboards='cd /path/to/mlops-ex && make port-forward-all'
   ```

## 🔄 Restarting After Cluster Changes

After deploying updates or restarting your cluster:

```bash
# 1. Stop existing port-forwards
make stop-port-forward

# 2. Wait for pods to be ready
watch kubectl get pods

# 3. Check all services
make check-dashboards

# 4. Restart port-forwarding
make port-forward-all
```

## 📚 Next Steps

- **Grafana**: Import custom dashboards from `infrastructure/kubernetes/monitoring/`
- **MLFlow**: Train your first model (see `ml-pipeline/README.md`)
- **Airflow**: Trigger your first DAG at http://localhost:8081
- **Evidently**: Generate drift reports (see `tests/ml-service/`)

## 🆘 Getting Help

```bash
# Show all available commands
make help

# Show all dashboard URLs
make dashboard-urls

# Check service status
make check-dashboards
make check-pods
```

For detailed documentation, see:
- Main README: [README.md](README.md)
- Dashboards section: [README.md#dashboards--uis](README.md#-dashboards--uis)
- Kafka events: [infrastructure/kubernetes/kafka/KAFKA_ARCHITECTURE.md](infrastructure/kubernetes/kafka/KAFKA_ARCHITECTURE.md)

---

**Happy monitoring! 🎉**

