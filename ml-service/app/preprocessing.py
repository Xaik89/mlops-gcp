"""
Feature preprocessing for Iris data.
"""
import numpy as np
import pandas as pd
from typing import Union


def preprocess_features(data: Union[pd.DataFrame, dict, list]) -> np.ndarray:
    """
    Preprocess Iris features for model prediction.
    
    Args:
        data: Input data as DataFrame, dict, or list
    
    Returns:
        Preprocessed feature array
    """
    # Convert to DataFrame if needed
    if isinstance(data, dict):
        df = pd.DataFrame([data])
    elif isinstance(data, list):
        df = pd.DataFrame(data)
    else:
        df = data.copy()
    
    # Expected feature columns
    feature_columns = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    
    # Ensure all required columns are present
    missing_cols = set(feature_columns) - set(df.columns)
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    
    # Select and order features
    X = df[feature_columns].values
    
    # Basic validation
    if np.any(np.isnan(X)):
        raise ValueError("Features contain NaN values")
    
    if np.any(X < 0):
        raise ValueError("Features contain negative values")
    
    # Note: In a production system, you might want to:
    # 1. Apply feature scaling (if used during training)
    # 2. Handle outliers
    # 3. Apply any transformations used during training
    
    # For Iris with Random Forest, we typically don't need scaling
    # But keep the preprocessing pipeline consistent with training
    
    return X


def validate_features(data: pd.DataFrame) -> bool:
    """
    Validate feature ranges for Iris data.
    
    Args:
        data: DataFrame with features
    
    Returns:
        True if valid, raises ValueError otherwise
    """
    feature_columns = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    
    # Check for missing columns
    missing_cols = set(feature_columns) - set(data.columns)
    if missing_cols:
        raise ValueError(f"Missing columns: {missing_cols}")
    
    # Check for NaN values
    if data[feature_columns].isnull().any().any():
        raise ValueError("Data contains null values")
    
    # Check reasonable ranges (based on Iris dataset)
    ranges = {
        'sepal_length': (0.0, 10.0),
        'sepal_width': (0.0, 10.0),
        'petal_length': (0.0, 10.0),
        'petal_width': (0.0, 10.0)
    }
    
    for col, (min_val, max_val) in ranges.items():
        if (data[col] < min_val).any() or (data[col] > max_val).any():
            raise ValueError(f"{col} values outside expected range [{min_val}, {max_val}]")
    
    return True


def postprocess_prediction(prediction: np.ndarray, probabilities: np.ndarray) -> dict:
    """
    Postprocess model prediction.
    
    Args:
        prediction: Predicted class (0, 1, or 2)
        probabilities: Class probabilities
    
    Returns:
        Dictionary with formatted prediction
    """
    class_names = {0: 'setosa', 1: 'versicolor', 2: 'virginica'}
    
    predicted_class = int(prediction)
    predicted_name = class_names[predicted_class]
    
    result = {
        'predicted_class': predicted_class,
        'predicted_class_name': predicted_name,
        'confidence': float(max(probabilities)),
        'probabilities': {
            class_names[i]: float(prob)
            for i, prob in enumerate(probabilities)
        }
    }
    
    return result

