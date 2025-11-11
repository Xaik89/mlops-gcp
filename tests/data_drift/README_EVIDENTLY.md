# Evidently AI Integration for YOLO Model Monitoring

This document explains how Evidently AI is integrated with the backend for automatic data drift monitoring.

## Architecture

1. **Backend (FastAPI)**: Collects prediction data from every `/invocations` request
2. **Evidently Collector**: Processes prediction data and generates reports every 50 predictions
3. **Shared Workspace**: Backend writes reports to `/workspace`, Evidently UI reads from it
4. **Evidently UI**: Displays reports and dashboards

## Setup

### 1. Deploy Backend with Evidently Support

The backend automatically collects prediction data. Make sure it's deployed with Evidently enabled:

```bash
helm upgrade --install backend ./infrastructure/kubernetes/backend \
    --set evidently.enabled=true \
    --set evidently.projectId="019a71e6-4f8e-72b0-a561-ecf6758139fd"
```

### 2. Deploy Evidently UI

```bash
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set ui.demoProjects=false \
    --set persistence.enabled=true
```

### 3. Port Forward Services

```bash
# Backend (for testing)
kubectl port-forward svc/backend 8000:8080

# Evidently UI
kubectl port-forward svc/evidently-ui 8001:8000
```

## Usage

### Running the Test Script

```bash
cd tests/data_drift
source venv/bin/activate
python test_yolo_drift_real.py
```

This script:
1. Sends 30 requests with a real image (reference data)
2. Sets the reference data in the backend
3. Sends 30 more real image requests + 20 dummy random image requests (current data)
4. Backend automatically generates Evidently reports every 50 predictions

### Manual Testing

1. **Set Reference Data** (after collecting some predictions):
   ```bash
   curl -X POST http://localhost:8000/evidently/reference
   ```

2. **Check Collection Stats**:
   ```bash
   curl http://localhost:8000/evidently/stats
   ```

3. **Send Predictions** (they're automatically collected):
   ```bash
   curl -X POST -F "file=@your_image.jpg" http://localhost:8000/invocations
   ```

## How It Works

1. **Prediction Collection**: Every `/invocations` request automatically calls `add_prediction()`
2. **Feature Extraction**: Predictions are converted to features:
   - Number of detections
   - Confidence scores (avg, max, min, std)
   - Class distribution
   - Box sizes and areas
3. **Report Generation**: Every 50 predictions, a drift report is generated
4. **Report Storage**: Reports are saved to `/workspace/projects/{PROJECT_ID}/report_{timestamp}.json`
5. **UI Display**: Evidently UI reads from the workspace and displays reports

## Configuration

Environment variables (set in backend deployment):
- `EVIDENTLY_WORKSPACE`: Workspace directory (default: `/workspace`)
- `EVIDENTLY_PROJECT_ID`: Your Evidently project ID
- `EVIDENTLY_MAX_SAMPLES`: Max samples to keep in memory (default: 1000)
- `EVIDENTLY_BATCH_SIZE`: Generate report every N samples (default: 50)

## Storage Note

The workspace uses a PersistentVolumeClaim with `ReadWriteOnce` access mode. This means:
- Only one pod can mount it at a time
- Both backend and Evidently UI pods need to be on the same node, OR
- Use a storage class that supports `ReadWriteMany` (like NFS) for true sharing

For production, consider:
- Using a shared NFS volume
- Having backend write to GCS and Evidently UI sync from there
- Using a sidecar container pattern

## Troubleshooting

1. **Reports not appearing in UI**:
   - Check if workspace is mounted: `kubectl exec <backend-pod> -- ls -la /workspace`
   - Check backend logs: `kubectl logs <backend-pod> | grep Evidently`
   - Verify project ID matches in both backend and UI

2. **Backend can't write reports**:
   - Check workspace permissions
   - Verify PVC is mounted correctly
   - Check Evidently is installed: `kubectl exec <backend-pod> -- pip list | grep evidently`

3. **UI shows empty dashboard**:
   - Ensure `demoProjects: false` in Evidently UI values
   - Check workspace contains reports: `kubectl exec <ui-pod> -- find /workspace -name "*.json"`
   - Refresh the browser

