# Data Drift Testing with Evidently AI

This directory contains tests and utilities for detecting data drift using Evidently AI.

## Setup

1. Create and activate a virtual environment:

```bash
cd tests/data_drift
virtualenv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

## Running the Test

Run the data drift test:

```bash
python test_yolo_drift_real.py
```

This will:
- Create a reference dataset and a current dataset with simulated drift
- Generate a data drift report using Evidently AI
- Save an HTML report to `data_drift_report.html`
- Assert that drift was detected

## Evidently UI

Evidently provides a web UI for visualizing data drift reports and monitoring ML models. You can run it in two ways:

### Option 1: Local Development (Recommended for Testing)

Run Evidently UI locally with demo projects:

```bash
# Activate your virtual environment
source venv/bin/activate

# Run with demo projects (for exploration)
evidently ui --demo-projects all

# Or run with your own workspace
evidently ui --workspace /path/to/your/workspace
```

Then visit `http://localhost:8000` in your browser.

### Option 2: Kubernetes Deployment (Recommended for Production)

Deploy Evidently UI to your Kubernetes cluster:

```bash
# Deploy with demo projects (for testing)
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set ui.demoProjects=true

# Or deploy with persistent storage for production use
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set ui.demoProjects=false \
    --set persistence.enabled=true \
    --set persistence.size=10Gi
```

Access the UI via port forwarding:

```bash
# Port forward the service (using port 8001 to avoid conflict with backend on 8000)
kubectl port-forward svc/evidently-ui 8001:8000

# Then visit http://localhost:8001
```

Or expose via LoadBalancer (modify `values.yaml`):

```bash
helm upgrade --install evidently-ui ./infrastructure/kubernetes/evidently-ui \
    --set service.type=LoadBalancer
```

Then get the external IP:

```bash
kubectl get svc evidently-ui
```

## API Usage

The test uses the Evidently API correctly:

```python
from evidently import Report
from evidently.presets import DataDriftPreset

# Create report with PSI method for drift detection
report = Report([
    DataDriftPreset(method="psi")
], include_tests="True")

# Run report: current_data first, then reference_data
my_eval = report.run(current_df, reference_df)

# Save HTML report
my_eval.save_html("report.html")

# Get results as dictionary
results = my_eval.dict()

# Check for drift
drifted_count_metric = next(
    (m for m in results['metrics'] if 'DriftedColumnsCount' in m['metric_id']), 
    None
)
if drifted_count_metric:
    drifted_count = drifted_count_metric['value']['count']
    print(f"Found {drifted_count} drifted column(s)")
```

## Notes

- The `method="psi"` parameter uses Population Stability Index (PSI) for drift detection
- You can also use other methods like `"ks"` (Kolmogorov-Smirnov) or `"chisquare"`
- The `include_tests="True"` parameter enables test results in the report
- Argument order: `report.run(current_data, reference_data)` - current first, then reference

## YOLO Model Monitoring

For monitoring your YOLO detection model, use the specialized script:

```bash
# Activate virtual environment
cd tests/data_drift
source venv/bin/activate

# Run YOLO drift detection
python test_yolo_drift_real.py

# Copy workspace to Evidently UI pod
./send_to_evidently_ui.sh
```

This script:
- Collects YOLO prediction data (detections, confidences, classes)
- Creates reference and current datasets
- Generates data drift reports
- Saves reports to the Evidently workspace

**Features monitored:**
- Number of detections per image
- Confidence score distributions (avg, max, min, std)
- Class distribution (which classes are detected)
- Box size distributions
- Total detection area

**To use with your actual backend:**
1. Update `BACKEND_URL` in `test_yolo_drift_real.py` to point to your backend
2. Modify the script to use your actual image paths
3. Adjust `NUM_REAL_REQUESTS` and `NUM_DUMMY_REQUESTS` as needed

**Project ID:** Update the `PROJECT_ID` in `test_yolo_drift_real.py` to match your Evidently UI project.

