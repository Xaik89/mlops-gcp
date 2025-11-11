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
    """Generate Evidently report and save to workspace."""
    global _reference_data
    
    if _reference_data is None:
        print("Warning: No reference data set. Skipping report generation.")
        return
    
    with _buffer_lock:
        if len(_prediction_buffer) < 10:  # Need at least 10 samples
            return
        current_df = pd.DataFrame(list(_prediction_buffer))
    
    try:
        from evidently import Report
        from evidently.presets import DataDriftPreset
        from evidently.ui.workspace import Workspace
        
        # Generate drift report
        report = Report([DataDriftPreset(method="psi")])
        my_eval = report.run(current_df, _reference_data)
        
        # Save to workspace
        workspace_dir = Path(EVIDENTLY_WORKSPACE)
        ws = Workspace(str(workspace_dir))
        
        try:
            project = ws.get_project(PROJECT_ID)
        except:
            # Create project if it doesn't exist
            project = ws.create_project(PROJECT_NAME)
            project.id = PROJECT_ID
            ws.save()
        
        # Save snapshot
        ws.add_snapshot(project.id, my_eval)
        print(f"✅ Evidently report saved to project {project.name}")
        
        # Print drift summary
        report_dict = my_eval.dict()
        drifted_metric = next(
            (m for m in report_dict.get('metrics', []) 
             if 'DriftedColumnsCount' in m.get('metric_id', '')),
            None
        )
        
        if drifted_metric:
            drifted_count = drifted_metric.get('value', {}).get('count', 0)
            drifted_share = drifted_metric.get('value', {}).get('share', 0)
            print(f"📊 Drift: {drifted_count} columns ({drifted_share*100:.1f}%)")
        
    except Exception as e:
        print(f"⚠️  Error generating Evidently report: {e}")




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

