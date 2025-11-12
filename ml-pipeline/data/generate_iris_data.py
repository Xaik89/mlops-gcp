"""
Generate Iris dataset with synthetic variations for MLOps pipeline testing.
"""
import numpy as np
import pandas as pd
from sklearn.datasets import load_iris
from datetime import datetime, timedelta
import argparse
import os


def generate_iris_data(n_samples=150, add_noise=False, drift_level=0.0, seed=None):
    """
    Generate Iris dataset with optional noise and drift.
    
    Args:
        n_samples: Number of samples to generate
        add_noise: Whether to add random noise to features
        drift_level: Amount of distribution drift (0.0 = no drift, 1.0 = max drift)
        seed: Random seed for reproducibility
    
    Returns:
        DataFrame with Iris data
    """
    if seed is not None:
        np.random.seed(seed)
    
    # Load original Iris dataset
    iris = load_iris()
    X = iris.data
    y = iris.target
    
    # Sample with replacement to get desired number of samples
    indices = np.random.choice(len(X), size=n_samples, replace=True)
    X_sampled = X[indices]
    y_sampled = y[indices]
    
    # Add noise if requested
    if add_noise:
        noise_std = 0.1 if drift_level == 0.0 else 0.1 + (drift_level * 0.3)
        noise = np.random.normal(0, noise_std, X_sampled.shape)
        X_sampled = X_sampled + noise
    
    # Add drift to simulate data distribution changes
    if drift_level > 0.0:
        # Shift mean of features proportional to drift level
        drift_shift = np.random.uniform(-drift_level, drift_level, X_sampled.shape[1])
        X_sampled = X_sampled + drift_shift
        
        # Scale features slightly
        scale_factor = 1.0 + (drift_level * 0.2 * np.random.uniform(-1, 1, X_sampled.shape[1]))
        X_sampled = X_sampled * scale_factor
    
    # Ensure features are non-negative (Iris features are measurements)
    X_sampled = np.maximum(X_sampled, 0.1)
    
    # Create DataFrame
    feature_names = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
    df = pd.DataFrame(X_sampled, columns=feature_names)
    df['target'] = y_sampled
    df['target_name'] = df['target'].map({0: 'setosa', 1: 'versicolor', 2: 'virginica'})
    
    # Add metadata
    df['timestamp'] = datetime.now()
    df['data_version'] = f"v{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    return df


def generate_time_series_data(days=30, samples_per_day=10, drift_start_day=None):
    """
    Generate time series of Iris data, optionally with drift starting at a specific day.
    
    Args:
        days: Number of days to generate data for
        samples_per_day: Number of samples per day
        drift_start_day: Day to start introducing drift (None = no drift)
    
    Returns:
        DataFrame with time series data
    """
    all_data = []
    start_date = datetime.now() - timedelta(days=days)
    
    for day in range(days):
        current_date = start_date + timedelta(days=day)
        
        # Calculate drift level
        drift_level = 0.0
        if drift_start_day is not None and day >= drift_start_day:
            # Gradually increase drift
            days_since_drift = day - drift_start_day
            drift_level = min(days_since_drift / 10.0, 0.5)  # Cap at 0.5
        
        # Generate data for this day
        daily_data = generate_iris_data(
            n_samples=samples_per_day,
            add_noise=True,
            drift_level=drift_level,
            seed=42 + day
        )
        
        # Update timestamp for this specific day
        daily_data['timestamp'] = current_date + pd.to_timedelta(
            np.random.uniform(0, 24, len(daily_data)), unit='h'
        )
        
        all_data.append(daily_data)
    
    return pd.concat(all_data, ignore_index=True)


def save_data(df, output_path, format='csv'):
    """
    Save data to file.
    
    Args:
        df: DataFrame to save
        output_path: Path to save file
        format: File format ('csv' or 'parquet')
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    if format == 'csv':
        df.to_csv(output_path, index=False)
    elif format == 'parquet':
        df.to_parquet(output_path, index=False)
    else:
        raise ValueError(f"Unsupported format: {format}")
    
    print(f"Saved {len(df)} samples to {output_path}")


def main():
    parser = argparse.ArgumentParser(description='Generate Iris dataset for MLOps pipeline')
    parser.add_argument('--output', type=str, default='data/iris_data.csv',
                        help='Output file path')
    parser.add_argument('--samples', type=int, default=150,
                        help='Number of samples to generate')
    parser.add_argument('--noise', action='store_true',
                        help='Add random noise to features')
    parser.add_argument('--drift', type=float, default=0.0,
                        help='Drift level (0.0 - 1.0)')
    parser.add_argument('--time-series', action='store_true',
                        help='Generate time series data')
    parser.add_argument('--days', type=int, default=30,
                        help='Number of days for time series')
    parser.add_argument('--samples-per-day', type=int, default=10,
                        help='Samples per day for time series')
    parser.add_argument('--drift-start-day', type=int, default=None,
                        help='Day to start drift in time series')
    parser.add_argument('--format', type=str, default='csv', choices=['csv', 'parquet'],
                        help='Output format')
    parser.add_argument('--seed', type=int, default=42,
                        help='Random seed')
    
    args = parser.parse_args()
    
    if args.time_series:
        print(f"Generating time series data for {args.days} days...")
        df = generate_time_series_data(
            days=args.days,
            samples_per_day=args.samples_per_day,
            drift_start_day=args.drift_start_day
        )
    else:
        print(f"Generating {args.samples} samples with drift level {args.drift}...")
        df = generate_iris_data(
            n_samples=args.samples,
            add_noise=args.noise,
            drift_level=args.drift,
            seed=args.seed
        )
    
    save_data(df, args.output, format=args.format)
    
    # Print statistics
    print("\nData statistics:")
    print(f"Total samples: {len(df)}")
    print(f"Features: {df.columns.tolist()}")
    print(f"\nTarget distribution:")
    print(df['target_name'].value_counts())
    print(f"\nFeature statistics:")
    print(df[['sepal_length', 'sepal_width', 'petal_length', 'petal_width']].describe())


if __name__ == '__main__':
    main()

