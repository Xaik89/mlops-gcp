"""
Evidently collector for drift monitoring on tabular ML predictions.
"""
import pandas as pd
from collections import deque
from threading import Lock
from typing import Dict, Any, Optional
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, DataQualityPreset
from evidently.test_suite import TestSuite
from evidently.tests import TestColumnDrift, TestShareOfDriftedColumns


# Thread-safe buffer for predictions
_prediction_buffer = deque(maxlen=1000)
_buffer_lock = Lock()

# Reference data for drift detection
_reference_data: Optional[pd.DataFrame] = None
_reference_lock = Lock()


def add_prediction(prediction_data: Dict[str, Any]):
    """
    Add a prediction to the buffer for drift monitoring.
    
    Args:
        prediction_data: Dictionary containing features and prediction
    """
    with _buffer_lock:
        _prediction_buffer.append(prediction_data)


def get_prediction_buffer() -> deque:
    """Get the current prediction buffer."""
    with _buffer_lock:
        return _prediction_buffer.copy()


def set_reference_data(reference_df: pd.DataFrame):
    """
    Set reference data for drift detection.
    
    Args:
        reference_df: DataFrame with reference data
    """
    global _reference_data
    
    with _reference_lock:
        _reference_data = reference_df.copy()
        print(f"Reference data set with {len(_reference_data)} samples")


def get_current_stats() -> Dict[str, Any]:
    """
    Get current statistics from the prediction buffer.
    
    Returns:
        Dictionary with statistics
    """
    with _buffer_lock:
        buffer_size = len(_prediction_buffer)
        
        if buffer_size == 0:
            return {
                "buffer_size": 0,
                "has_reference": _reference_data is not None
            }
        
        # Convert buffer to DataFrame
        current_df = pd.DataFrame(list(_prediction_buffer))
        
        # Basic statistics
        stats = {
            "buffer_size": buffer_size,
            "has_reference": _reference_data is not None,
            "feature_stats": {},
            "prediction_distribution": {}
        }
        
        # Feature statistics
        feature_cols = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
        for col in feature_cols:
            if col in current_df.columns:
                stats["feature_stats"][col] = {
                    "mean": float(current_df[col].mean()),
                    "std": float(current_df[col].std()),
                    "min": float(current_df[col].min()),
                    "max": float(current_df[col].max())
                }
        
        # Prediction distribution
        if 'predicted_class_name' in current_df.columns:
            pred_counts = current_df['predicted_class_name'].value_counts().to_dict()
            stats["prediction_distribution"] = {k: int(v) for k, v in pred_counts.items()}
        
        return stats


def get_drift_stats() -> Dict[str, Any]:
    """
    Calculate drift statistics using Evidently.
    
    Returns:
        Dictionary with drift statistics
    """
    with _buffer_lock:
        records = list(_prediction_buffer)

    with _reference_lock:
        meta = {"buffer_size": len(records), "has_reference": _reference_data is not None}
        if len(records) < 30:
            return {
                **meta,
                "status": "insufficient_data",
                "message": f"Need at least 30 samples, have {len(records)}",
                "data_drift_score": 0.0,
                "concept_drift": False,
            }
        current_df = pd.DataFrame(records)
        if _reference_data is None:
            return {
                **meta,
                "status": "no_reference",
                "message": "No reference data set",
                "data_drift_score": 0.0,
                "concept_drift": False
            }
        
        try:
            # Prepare data for Evidently
            feature_cols = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
            
            reference = _reference_data[feature_cols].copy()
            current = current_df[feature_cols].copy()
            
            # Create drift report
            report = Report(metrics=[DataDriftPreset()])
            report.run(reference_data=reference, current_data=current)
            
            # Extract drift metrics
            report_dict = report.as_dict()
            
            # Get number of drifted features
            drift_metrics = report_dict.get('metrics', [])
            n_drifted = 0
            n_features = len(feature_cols)
            
            for metric in drift_metrics:
                if metric.get('metric') == 'DatasetDriftMetric':
                    result = metric.get('result', {})
                    n_drifted = result.get('number_of_drifted_columns', 0)
                    break
            
            drift_score = n_drifted / n_features if n_features > 0 else 0.0
            
            # Check for concept drift (change in prediction distribution)
            concept_drift = False
            if 'predicted_class_name' in _reference_data.columns and 'predicted_class_name' in current_df.columns:
                ref_dist = _reference_data['predicted_class_name'].value_counts(normalize=True)
                cur_dist = current_df['predicted_class_name'].value_counts(normalize=True)
                
                # Simple check: if distribution changes significantly
                for class_name in ref_dist.index:
                    if class_name in cur_dist.index:
                        diff = abs(ref_dist[class_name] - cur_dist[class_name])
                        if diff > 0.2:  # 20% change threshold
                            concept_drift = True
                            break
            
            return {
                **meta,
                "status": "success",
                "data_drift_score": float(drift_score),
                "n_drifted_features": int(n_drifted),
                "n_features": int(n_features),
                "concept_drift": concept_drift,
                "current_samples": len(current_df),
                "reference_samples": len(_reference_data)
            }
        
        except Exception as e:
            print(f"Error calculating drift: {e}")
            return {
                **meta,
                "status": "error",
                "message": str(e),
                "data_drift_score": 0.0,
                "concept_drift": False
            }


def generate_drift_report(output_path: str = "/tmp/drift_report.html"):
    """
    Generate a detailed HTML drift report.
    
    Args:
        output_path: Path to save the HTML report
    """
    with _buffer_lock:
        if len(_prediction_buffer) < 30:
            raise ValueError(f"Need at least 30 samples, have {len(_prediction_buffer)}")
        
        current_df = pd.DataFrame(list(_prediction_buffer))
    
    with _reference_lock:
        if _reference_data is None:
            raise ValueError("No reference data set")
        
        feature_cols = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
        
        reference = _reference_data[feature_cols].copy()
        current = current_df[feature_cols].copy()
        
        # Create comprehensive report
        report = Report(metrics=[
            DataDriftPreset(),
            DataQualityPreset()
        ])
        
        report.run(reference_data=reference, current_data=current)
        report.save_html(output_path)
        
        print(f"Drift report saved to {output_path}")

