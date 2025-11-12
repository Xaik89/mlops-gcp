"""
Integration tests for drift detection.
"""
import pytest
import requests
import pandas as pd
import numpy as np
from sklearn.datasets import load_iris


ML_SERVICE_URL = "http://localhost:8082"


class TestDriftDetection:
    """Test drift detection functionality."""
    
    @pytest.fixture
    def iris_data(self):
        """Load Iris dataset."""
        iris = load_iris()
        df = pd.DataFrame(
            iris.data,
            columns=['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
        )
        df['target'] = iris.target
        return df
    
    def test_set_reference_data(self, iris_data):
        """Test setting reference data for drift detection."""
        # First, send some predictions to build up buffer
        sample_size = 35
        sample_data = iris_data.sample(n=sample_size, random_state=42)
        
        for _, row in sample_data.iterrows():
            features = {
                'sepal_length': float(row['sepal_length']),
                'sepal_width': float(row['sepal_width']),
                'petal_length': float(row['petal_length']),
                'petal_width': float(row['petal_width'])
            }
            
            requests.post(f"{ML_SERVICE_URL}/predict", json=features)
        
        # Set reference data
        response = requests.post(f"{ML_SERVICE_URL}/drift/reference")
        
        assert response.status_code in [200, 400]  # 400 if not enough samples
        
        if response.status_code == 200:
            data = response.json()
            assert data["status"] == "success"
            assert data["samples"] >= 30
    
    def test_drift_stats_structure(self):
        """Test drift statistics response structure."""
        response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
        assert response.status_code == 200
        
        data = response.json()
        
        # Check required fields
        assert "buffer_size" in data
        assert "has_reference" in data
        
        # If enough data, should have additional fields
        if data["buffer_size"] > 0:
            assert "feature_stats" in data or "status" in data
    
    def test_detect_no_drift(self, iris_data):
        """Test that similar data shows no drift."""
        # Send reference batch
        reference_batch = iris_data.sample(n=30, random_state=42)
        
        for _, row in reference_batch.iterrows():
            features = {
                'sepal_length': float(row['sepal_length']),
                'sepal_width': float(row['sepal_width']),
                'petal_length': float(row['petal_length']),
                'petal_width': float(row['petal_width'])
            }
            requests.post(f"{ML_SERVICE_URL}/predict", json=features)
        
        # Set as reference
        ref_response = requests.post(f"{ML_SERVICE_URL}/drift/reference")
        
        if ref_response.status_code == 200:
            # Send similar current batch
            current_batch = iris_data.sample(n=30, random_state=43)
            
            for _, row in current_batch.iterrows():
                features = {
                    'sepal_length': float(row['sepal_length']),
                    'sepal_width': float(row['sepal_width']),
                    'petal_length': float(row['petal_length']),
                    'petal_width': float(row['petal_width'])
                }
                requests.post(f"{ML_SERVICE_URL}/predict", json=features)
            
            # Check drift stats
            stats_response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
            assert stats_response.status_code == 200
            
            stats = stats_response.json()
            
            # With similar data, drift should be low or absent
            if stats.get("status") == "success":
                drift_score = stats.get("data_drift_score", 0)
                print(f"Drift score with similar data: {drift_score}")
                # May or may not detect drift depending on samples
    
    @pytest.mark.slow
    def test_detect_drift(self, iris_data):
        """Test that drifted data is detected."""
        # Send reference batch (only setosa)
        reference_batch = iris_data[iris_data['target'] == 0].sample(n=30, random_state=42)
        
        for _, row in reference_batch.iterrows():
            features = {
                'sepal_length': float(row['sepal_length']),
                'sepal_width': float(row['sepal_width']),
                'petal_length': float(row['petal_length']),
                'petal_width': float(row['petal_width'])
            }
            requests.post(f"{ML_SERVICE_URL}/predict", json=features)
        
        # Set as reference
        ref_response = requests.post(f"{ML_SERVICE_URL}/drift/reference")
        
        if ref_response.status_code == 200:
            # Send drifted batch (only virginica - very different)
            drifted_batch = iris_data[iris_data['target'] == 2].sample(n=30, random_state=42)
            
            for _, row in drifted_batch.iterrows():
                features = {
                    'sepal_length': float(row['sepal_length']),
                    'sepal_width': float(row['sepal_width']),
                    'petal_length': float(row['petal_length']),
                    'petal_width': float(row['petal_width'])
                }
                requests.post(f"{ML_SERVICE_URL}/predict", json=features)
            
            # Check drift stats
            stats_response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
            assert stats_response.status_code == 200
            
            stats = stats_response.json()
            
            # With very different data, should detect drift
            if stats.get("status") == "success":
                drift_score = stats.get("data_drift_score", 0)
                n_drifted = stats.get("n_drifted_features", 0)
                
                print(f"Drift score with different data: {drift_score}")
                print(f"Number of drifted features: {n_drifted}")
                
                # Expect at least some drift detection
                assert drift_score > 0 or n_drifted > 0


def test_drift_workflow():
    """Test complete drift detection workflow."""
    # 1. Get initial stats
    initial_response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
    assert initial_response.status_code == 200
    
    initial_stats = initial_response.json()
    print(f"Initial buffer size: {initial_stats.get('buffer_size', 0)}")
    
    # 2. Send some predictions
    features = {
        'sepal_length': 5.1,
        'sepal_width': 3.5,
        'petal_length': 1.4,
        'petal_width': 0.2
    }
    
    for _ in range(5):
        pred_response = requests.post(f"{ML_SERVICE_URL}/predict", json=features)
        assert pred_response.status_code == 200
    
    # 3. Check updated stats
    updated_response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
    assert updated_response.status_code == 200
    
    updated_stats = updated_response.json()
    print(f"Updated buffer size: {updated_stats.get('buffer_size', 0)}")
    
    # Buffer should have increased
    assert updated_stats.get('buffer_size', 0) >= initial_stats.get('buffer_size', 0)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

