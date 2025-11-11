"""
YOLO Model Data Drift Detection for Evidently UI

This script collects YOLO model predictions and sends them to Evidently UI
for monitoring data drift in detection patterns, confidence scores, and class distributions.
"""

import pandas as pd
import numpy as np
import requests
import json
import os
from datetime import datetime
from pathlib import Path
from evidently import Report
from evidently.presets import DataDriftPreset, DataSummaryPreset

# Configuration
EVIDENTLY_WORKSPACE = os.environ.get("EVIDENTLY_WORKSPACE", "./evidently_workspace")
PROJECT_ID = "019a71e6-4f8e-72b0-a561-ecf6758139fd"  # Your project ID
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def collect_yolo_predictions(num_samples=50, backend_url=BACKEND_URL):
    """
    Collect YOLO predictions from the backend API or generate simulated data.
    
    In production, this would call your backend API. For now, we'll simulate
    realistic YOLO detection data based on the model's output format.
    """
    predictions_data = []
    
    # Simulate YOLO predictions
    # In production, replace this with actual API calls:
    # response = requests.post(f"{backend_url}/invocations", files={"file": image_file})
    
    np.random.seed(42)  # For reproducibility
    
    for i in range(num_samples):
        # Simulate number of detections per image (0-10)
        num_detections = np.random.poisson(3)
        
        if num_detections == 0:
            # No detections
            predictions_data.append({
                'num_detections': 0,
                'avg_confidence': 0.0,
                'max_confidence': 0.0,
                'class_0': 0,  # person
                'class_1': 0,  # bicycle
                'class_2': 0,  # car
                'class_3': 0,  # motorcycle
                'class_4': 0,  # airplane
                'class_5': 0,  # bus
                'class_6': 0,  # train
                'class_7': 0,  # truck
                'class_8': 0,  # boat
                'class_9': 0,  # traffic_light
                'total_area': 0.0,
                'avg_box_size': 0.0,
            })
        else:
            # Generate detections
            confidences = np.random.beta(2, 1, num_detections) * 0.5 + 0.25  # 0.25-0.75
            classes = np.random.choice(10, num_detections)  # COCO classes 0-9
            
            # Simulate box sizes (normalized)
            box_areas = np.random.uniform(0.01, 0.3, num_detections)
            
            # Create class counts
            class_counts = {f'class_{j}': 0 for j in range(10)}
            for cls in classes:
                class_counts[f'class_{cls}'] += 1
            
            predictions_data.append({
                'num_detections': num_detections,
                'avg_confidence': float(np.mean(confidences)),
                'max_confidence': float(np.max(confidences)),
                'min_confidence': float(np.min(confidences)),
                'std_confidence': float(np.std(confidences)),
                **class_counts,
                'total_area': float(np.sum(box_areas)),
                'avg_box_size': float(np.mean(box_areas)),
            })
    
    return pd.DataFrame(predictions_data)


def create_reference_dataset():
    """Create reference dataset (baseline from training/initial deployment)."""
    print("Creating reference dataset...")
    # Simulate baseline data with different distribution
    np.random.seed(123)  # Different seed for reference
    
    reference_data = []
    for i in range(100):
        num_detections = np.random.poisson(2.5)  # Slightly lower average
        
        if num_detections == 0:
            reference_data.append({
                'num_detections': 0,
                'avg_confidence': 0.0,
                'max_confidence': 0.0,
                'min_confidence': 0.0,
                'std_confidence': 0.0,
                **{f'class_{j}': 0 for j in range(10)},
                'total_area': 0.0,
                'avg_box_size': 0.0,
            })
        else:
            confidences = np.random.beta(2.5, 1.2, num_detections) * 0.4 + 0.3  # 0.3-0.7
            classes = np.random.choice(10, num_detections, p=[0.3, 0.1, 0.2, 0.05, 0.05, 0.1, 0.05, 0.1, 0.03, 0.02])
            box_areas = np.random.uniform(0.02, 0.25, num_detections)
            
            class_counts = {f'class_{j}': 0 for j in range(10)}
            for cls in classes:
                class_counts[f'class_{cls}'] += 1
            
            reference_data.append({
                'num_detections': num_detections,
                'avg_confidence': float(np.mean(confidences)),
                'max_confidence': float(np.max(confidences)),
                'min_confidence': float(np.min(confidences)),
                'std_confidence': float(np.std(confidences)),
                **class_counts,
                'total_area': float(np.sum(box_areas)),
                'avg_box_size': float(np.mean(box_areas)),
            })
    
    return pd.DataFrame(reference_data)


def generate_drift_report(reference_df, current_df, workspace_path, project_id):
    """Generate data drift report and save to Evidently workspace."""
    
    print("Generating data drift report...")
    
    # Create workspace directory structure
    workspace_dir = Path(workspace_path)
    project_dir = workspace_dir / "projects" / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate report
    report = Report([
        DataDriftPreset(method="psi"),
        DataSummaryPreset(),
    ], include_tests="True")
    
    my_eval = report.run(current_df, reference_df)
    
    # Save report as JSON (Evidently UI format)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = project_dir / f"report_{timestamp}.json"
    
    # Save as JSON
    with open(report_file, 'w') as f:
        json.dump(my_eval.dict(), f, indent=2, default=str)
    
    print(f"Report saved to: {report_file}")
    
    # Also save HTML for local inspection
    html_file = project_dir / f"report_{timestamp}.html"
    my_eval.save_html(str(html_file))
    print(f"HTML report saved to: {html_file}")
    
    # Print drift summary
    report_dict = my_eval.dict()
    drifted_count_metric = next(
        (m for m in report_dict.get('metrics', []) if 'DriftedColumnsCount' in m.get('metric_id', '')),
        None
    )
    
    if drifted_count_metric:
        drifted_count = drifted_count_metric.get('value', {}).get('count', 0)
        drifted_share = drifted_count_metric.get('value', {}).get('share', 0)
        print(f"\n📊 Drift Summary:")
        print(f"   Drifted columns: {drifted_count} ({drifted_share*100:.1f}%)")
    
    return my_eval


def main():
    """Main function to run YOLO drift detection."""
    print("=" * 60)
    print("YOLO Model Data Drift Detection")
    print("=" * 60)
    
    # Create reference dataset (baseline)
    reference_df = create_reference_dataset()
    print(f"Reference dataset: {len(reference_df)} samples")
    
    # Collect current predictions
    current_df = collect_yolo_predictions(num_samples=50)
    print(f"Current dataset: {len(current_df)} samples")
    
    # Generate and save report
    report = generate_drift_report(
        reference_df=reference_df,
        current_df=current_df,
        workspace_path=EVIDENTLY_WORKSPACE,
        project_id=PROJECT_ID
    )
    
    print("\n✅ Data drift report generated successfully!")
    print(f"\nTo view in Evidently UI:")
    print(f"1. Copy the workspace directory to your Evidently UI pod:")
    print(f"   kubectl cp {EVIDENTLY_WORKSPACE} <pod-name>:/workspace")
    print(f"2. Or enable persistence in the Helm chart and mount the workspace")
    print(f"3. Refresh your Evidently UI dashboard")


if __name__ == "__main__":
    main()

