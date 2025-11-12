"""
Data preprocessing and feature engineering for Iris dataset.
"""
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from typing import Tuple


def load_data_from_gcs(gcs_uri: str) -> pd.DataFrame:
    """
    Load data from Google Cloud Storage.
    
    Args:
        gcs_uri: GCS URI (gs://bucket/path/to/file.csv)
    
    Returns:
        DataFrame with loaded data
    """
    from google.cloud import storage
    import io
    
    # Parse GCS URI
    if not gcs_uri.startswith('gs://'):
        raise ValueError(f"Invalid GCS URI: {gcs_uri}")
    
    path_parts = gcs_uri[5:].split('/', 1)
    bucket_name = path_parts[0]
    gcs_path = path_parts[1] if len(path_parts) > 1 else ''
    
    # Download file
    client = storage.Client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(gcs_path)
    
    content = blob.download_as_bytes()
    df = pd.read_csv(io.BytesIO(content))
    
    print(f"Loaded {len(df)} samples from {gcs_uri}")
    return df


def load_local_data(file_path: str) -> pd.DataFrame:
    """
    Load data from local file.
    
    Args:
        file_path: Path to local CSV file
    
    Returns:
        DataFrame with loaded data
    """
    df = pd.read_csv(file_path)
    print(f"Loaded {len(df)} samples from {file_path}")
    return df


def preprocess_data(
    df: pd.DataFrame,
    target_column: str = 'target',
    feature_columns: list = None,
    test_size: float = 0.2,
    random_state: int = 42,
    scale_features: bool = False
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, StandardScaler]:
    """
    Preprocess data for training.
    
    Args:
        df: Input DataFrame
        target_column: Name of target column
        feature_columns: List of feature column names (None = auto-detect)
        test_size: Fraction of data for test set
        random_state: Random seed
        scale_features: Whether to scale features
    
    Returns:
        X_train, X_test, y_train, y_test, scaler
    """
    # Auto-detect feature columns if not provided
    if feature_columns is None:
        feature_columns = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    
    # Extract features and target
    X = df[feature_columns].values
    y = df[target_column].values
    
    # Validate data
    assert not np.any(np.isnan(X)), "Features contain NaN values"
    assert not np.any(np.isnan(y)), "Target contains NaN values"
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        test_size=test_size,
        random_state=random_state,
        stratify=y  # Maintain class distribution
    )
    
    print(f"Training samples: {len(X_train)}")
    print(f"Test samples: {len(X_test)}")
    print(f"Class distribution in training: {np.bincount(y_train)}")
    
    # Scale features if requested
    scaler = None
    if scale_features:
        scaler = StandardScaler()
        X_train = scaler.fit_transform(X_train)
        X_test = scaler.transform(X_test)
        print("Features scaled using StandardScaler")
    
    return X_train, X_test, y_train, y_test, scaler


def create_feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create additional engineered features (optional for Iris).
    
    Args:
        df: Input DataFrame
    
    Returns:
        DataFrame with additional features
    """
    df_eng = df.copy()
    
    # Add some engineered features (examples)
    df_eng['sepal_area'] = df_eng['sepal_length'] * df_eng['sepal_width']
    df_eng['petal_area'] = df_eng['petal_length'] * df_eng['petal_width']
    df_eng['sepal_aspect_ratio'] = df_eng['sepal_length'] / (df_eng['sepal_width'] + 1e-6)
    df_eng['petal_aspect_ratio'] = df_eng['petal_length'] / (df_eng['petal_width'] + 1e-6)
    
    return df_eng


def validate_data_quality(df: pd.DataFrame) -> bool:
    """
    Validate data quality before training.
    
    Args:
        df: Input DataFrame
    
    Returns:
        True if validation passes
    
    Raises:
        ValueError: If validation fails
    """
    # Check for missing values
    if df.isnull().any().any():
        raise ValueError("Data contains missing values")
    
    # Check required columns
    required_cols = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width', 'target']
    missing_cols = set(required_cols) - set(df.columns)
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")
    
    # Check target values
    if not df['target'].isin([0, 1, 2]).all():
        raise ValueError("Target values must be 0, 1, or 2")
    
    # Check feature ranges
    feature_cols = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    for col in feature_cols:
        if (df[col] < 0).any():
            raise ValueError(f"{col} contains negative values")
        if (df[col] > 100).any():
            raise ValueError(f"{col} contains unrealistic values (> 100)")
    
    # Check class balance
    class_counts = df['target'].value_counts()
    if class_counts.min() < 5:
        raise ValueError("Some classes have too few samples (< 5)")
    
    print("Data quality validation passed")
    return True

