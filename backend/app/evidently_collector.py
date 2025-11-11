"""
Evidently AI Data Collector for YOLO Model Monitoring

This module collects prediction data and periodically generates Evidently reports
to monitor data drift and model performance.
"""

import os
import json
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
from threading import Lock
from collections import deque
from typing import List, Dict, Optional

# Configuration
EVIDENTLY_WORKSPACE = os.environ.get("EVIDENTLY_WORKSPACE", "/workspace")
PROJECT_ID = os.environ.get("EVIDENTLY_PROJECT_ID", "019a7203-033f-7dac-9bea-0186e734b887")
PROJECT_NAME = os.environ.get("EVIDENTLY_PROJECT_NAME", "Yolo-Detection-ex")  # Fallback to find by name
MAX_SAMPLES = int(os.environ.get("EVIDENTLY_MAX_SAMPLES", "1000"))  # Max samples to keep in memory
BATCH_SIZE = int(os.environ.get("EVIDENTLY_BATCH_SIZE", "50"))  # Generate report every N samples

# Thread-safe data storage
_prediction_buffer = deque(maxlen=MAX_SAMPLES)
_buffer_lock = Lock()
_reference_data: Optional[pd.DataFrame] = None


def extract_prediction_features(predictions: List[Dict]) -> Dict:
    """
    Extract features from YOLO predictions for drift detection.
    
    Args:
        predictions: List of detection dictionaries with 'box', 'confidence', 'class_id'
    
    Returns:
        Dictionary with extracted features
    """
    if not predictions:
        return {
            'num_detections': 0,
            'avg_confidence': 0.0,
            'max_confidence': 0.0,
            'min_confidence': 0.0,
            'std_confidence': 0.0,
            **{f'class_{i}': 0 for i in range(10)},  # COCO classes 0-9
            'total_area': 0.0,
            'avg_box_size': 0.0,
        }
    
    confidences = [p['confidence'] for p in predictions]
    class_ids = [p['class_id'] for p in predictions]
    boxes = [p['box'] for p in predictions]
    
    # Calculate box areas (normalized)
    areas = []
    for box in boxes:
        x1, y1, x2, y2 = box
        area = abs((x2 - x1) * (y2 - y1)) / (640 * 640)  # Normalize by input size
        areas.append(area)
    
    # Count classes
    class_counts = {f'class_{i}': 0 for i in range(10)}
    for cls_id in class_ids:
        if 0 <= cls_id < 10:
            class_counts[f'class_{cls_id}'] += 1
    
    return {
        'num_detections': len(predictions),
        'avg_confidence': float(np.mean(confidences)),
        'max_confidence': float(np.max(confidences)),
        'min_confidence': float(np.min(confidences)),
        'std_confidence': float(np.std(confidences)),
        **class_counts,
        'total_area': float(np.sum(areas)),
        'avg_box_size': float(np.mean(areas)) if areas else 0.0,
    }


def add_prediction(predictions: List[Dict]):
    """
    Add a prediction to the buffer for drift detection.
    
    Args:
        predictions: List of detection dictionaries from YOLO model
    """
    features = extract_prediction_features(predictions)
    
    with _buffer_lock:
        _prediction_buffer.append(features)
        
        # Generate report if we have enough samples
        if len(_prediction_buffer) >= BATCH_SIZE and len(_prediction_buffer) % BATCH_SIZE == 0:
            try:
                generate_report()
            except Exception as e:
                print(f"Error generating Evidently report: {e}")


def set_reference_data(reference_df: pd.DataFrame):
    """Set the reference dataset for drift comparison."""
    global _reference_data
    _reference_data = reference_df.copy()


def generate_report():
    """Generate Evidently report and dashboard from buffered predictions."""
    global _reference_data
    
    if _reference_data is None:
        print("Warning: No reference data set. Skipping report generation.")
        return
    
    with _buffer_lock:
        if len(_prediction_buffer) < 10:  # Need at least 10 samples
            return
        
        # Convert buffer to DataFrame
        current_data = list(_prediction_buffer)
        current_df = pd.DataFrame(current_data)
    
    try:
        from evidently import Report
        from evidently.presets import DataDriftPreset, DataSummaryPreset
        
        # Generate report
        report = Report([
            DataDriftPreset(method="psi"),
            DataSummaryPreset(),
        ], include_tests="True")
        
        my_eval = report.run(current_df, _reference_data)
        
        # Save to workspace using Evidently workspace API
        workspace_dir = Path(EVIDENTLY_WORKSPACE)
        
        try:
            from evidently.ui.workspace import Workspace
            ws = Workspace(str(workspace_dir))
            project = None
            
            # Try to find by ID first
            try:
                project = ws.get_project(PROJECT_ID)
            except:
                pass
            
            # If not found, try to find by name
            if project is None:
                projects = ws.list_projects()
                project = next((p for p in projects if p.name == PROJECT_NAME), None)
            
            if project:
                # Save report as a run/snapshot using workspace API
                # my_eval is a Snapshot object returned by report.run()
                # This ensures Evidently UI can read it properly
                try:
                    # Use add_run to save the snapshot (my_eval is a Snapshot)
                    run = ws.add_run(str(project.id), my_eval)
                    print(f"Evidently report saved as snapshot: Run ID {run.id}")
                    project_dir = workspace_dir / "projects" / str(project.id)
                except Exception as e:
                    print(f"Warning: Could not save via workspace API: {e}")
                    # Fallback: save directly to project directory
                    project_dir = workspace_dir / "projects" / str(project.id)
                    project_dir.mkdir(parents=True, exist_ok=True)
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    report_file = project_dir / f"snapshot_{timestamp}.json"
                    with open(report_file, 'w') as f:
                        json.dump(my_eval.dict(), f, indent=2, default=str)
                    print(f"Evidently report saved (fallback): {report_file}")
            else:
                # Fallback if project not found
                project_dir = workspace_dir / "projects" / PROJECT_ID
                project_dir.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                report_file = project_dir / f"snapshot_{timestamp}.json"
                with open(report_file, 'w') as f:
                    json.dump(my_eval.dict(), f, indent=2, default=str)
                print(f"Evidently report saved (fallback): {report_file}")
        except Exception as e:
            # Fallback if workspace API not available
            print(f"Warning: Workspace API error: {e}")
            project_dir = workspace_dir / "projects" / PROJECT_ID
            project_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_file = project_dir / f"snapshot_{timestamp}.json"
            with open(report_file, 'w') as f:
                json.dump(my_eval.dict(), f, indent=2, default=str)
            print(f"Evidently report saved (fallback): {report_file}")
        
        # Create/update dashboard configuration
        # Evidently UI automatically creates dashboards from reports, but we can also
        # create a dashboard config file for custom panels
        dashboard_config_file = project_dir / "dashboard_config.json"
        create_dashboard_config(dashboard_config_file, my_eval.dict())
        
        # Print drift summary
        report_dict = my_eval.dict()
        drifted_count_metric = next(
            (m for m in report_dict.get('metrics', []) if 'DriftedColumnsCount' in m.get('metric_id', '')),
            None
        )
        
        if drifted_count_metric:
            drifted_count = drifted_count_metric.get('value', {}).get('count', 0)
            drifted_share = drifted_count_metric.get('value', {}).get('share', 0)
            print(f"Evidently drift detected: {drifted_count} columns ({drifted_share*100:.1f}%)")
        
    except ImportError:
        print("Warning: Evidently not installed. Install with: pip install evidently")
    except Exception as e:
        print(f"Error generating Evidently report: {e}")


def create_dashboard_config(config_file: Path, report_dict: Dict):
    """
    Create dashboard configuration for Evidently UI.
    
    Evidently UI automatically creates dashboards from reports, but this function
    creates a config file that can be used to customize dashboard panels.
    """
    # Extract metrics for dashboard panels
    metrics = report_dict.get('metrics', [])
    
    # Create dashboard config with key metrics as panels
    dashboard_config = {
        "name": "YOLO Model Monitoring Dashboard",
        "panels": []
    }
    
    # Add panels for important metrics
    for metric in metrics:
        metric_id = metric.get('metric_id', '')
        value = metric.get('value', {})
        
        # Create panel for drifted columns count
        if 'DriftedColumnsCount' in metric_id:
            dashboard_config["panels"].append({
                "type": "metric",
                "title": "Drifted Columns",
                "metric_id": metric_id,
                "visualization": "number"
            })
        
        # Create panels for confidence metrics
        elif 'avg_confidence' in metric_id.lower() or 'confidence' in metric_id.lower():
            dashboard_config["panels"].append({
                "type": "metric",
                "title": "Confidence Metrics",
                "metric_id": metric_id,
                "visualization": "line"
            })
        
        # Create panels for detection counts
        elif 'num_detections' in metric_id.lower() or 'detections' in metric_id.lower():
            dashboard_config["panels"].append({
                "type": "metric",
                "title": "Detection Count",
                "metric_id": metric_id,
                "visualization": "bar"
            })
    
    # Save dashboard config (Evidently UI will use this if present)
    try:
        with open(config_file, 'w') as f:
            json.dump(dashboard_config, f, indent=2)
        print(f"Dashboard config saved: {config_file}")
    except Exception as e:
        print(f"Warning: Could not save dashboard config: {e}")


def get_current_stats() -> Dict:
    """Get current statistics from the buffer."""
    with _buffer_lock:
        if not _prediction_buffer:
            return {"count": 0}
        
        df = pd.DataFrame(list(_prediction_buffer))
        return {
            "count": len(df),
            "avg_detections": float(df['num_detections'].mean()),
            "avg_confidence": float(df['avg_confidence'].mean()),
        }

