# Data Drift Detection with Evidently AI

Automated data drift monitoring for YOLO predictions using Evidently AI.

## How It Works

The backend automatically:
1. Collects prediction features (detections, confidences, classes, box sizes)
2. Generates drift reports every 50 predictions
3. Saves reports to shared workspace
4. Evidently UI displays reports in dashboards

## Setup

```bash
# Deploy Evidently UI
helm upgrade --install evidently-ui ../../infrastructure/kubernetes/evidently-ui \
    --set persistence.enabled=true

# Access UI
kubectl port-forward svc/evidently-ui 8001:8000
# Open http://localhost:8001
```

## Running Tests

```bash
# Install dependencies
pip install -r requirements.txt

# Set test image path (optional)
export TEST_IMAGE_PATH=/path/to/test.jpg
export BACKEND_URL=http://localhost:8000

# Port forward backend if running in k8s
kubectl port-forward svc/backend 8000:8080

# Run test
python test_yolo_drift_real.py
```

This will:
1. Send 30 real image requests (reference data)
2. Set reference data in backend
3. Send 30 real + 20 dummy requests (current data)
4. Backend auto-generates drift reports
5. View results in Evidently UI

## API Endpoints

```bash
# Check collection stats
curl http://localhost:8000/evidently/stats

# Set reference data (after collecting predictions)
curl -X POST http://localhost:8000/evidently/reference
```

## Configuration

Set in backend deployment (`infrastructure/kubernetes/backend/values.yaml`):

```yaml
evidently:
  enabled: true
  workspace: "/workspace"
  projectId: "your-project-id"
  persistence:
    enabled: true
    existingClaim: "evidently-ui-workspace"
```

## Monitored Features

- Number of detections per image
- Confidence scores (avg, max, min, std)
- Class distribution (0-9)
- Bounding box sizes and areas

## Notes

- **Shared Storage**: Backend and Evidently UI share the same PVC
- **Batch Size**: Reports generated every 50 predictions (configurable via `EVIDENTLY_BATCH_SIZE`)
- **Reference Data**: Must be set via `/evidently/reference` endpoint before drift detection works
- **Test Images**: Use `TEST_IMAGE_PATH` env var or script uses dummy images
