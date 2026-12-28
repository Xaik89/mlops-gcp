"""
Integration tests for ML service predictions.
"""
import pytest
import requests
import time
from typing import Dict, Any


# Test configuration
ML_SERVICE_URL = "http://localhost:8082"  # Adjust based on port-forward


class TestMLServiceHealth:
    """Test ML service health and availability."""
    
    def test_health_endpoint(self):
        """Test health check endpoint."""
        response = requests.get(f"{ML_SERVICE_URL}/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] in ["ok", "degraded"]
        assert "model_loaded" in data
    
    def test_metrics_endpoint(self):
        """Test Prometheus metrics endpoint."""
        response = requests.get(f"{ML_SERVICE_URL}/metrics")
        assert response.status_code == 200
        
        # Check for Prometheus format
        content = response.text
        assert "ml_service_requests_total" in content or "# HELP" in content


class TestPredictions:
    """Test prediction endpoints."""
    
    @pytest.fixture
    def sample_features(self) -> Dict[str, float]:
        """Sample Iris features."""
        return {
            "sepal_length": 5.1,
            "sepal_width": 3.5,
            "petal_length": 1.4,
            "petal_width": 0.2
        }
    
    def test_single_prediction(self, sample_features):
        """Test single prediction endpoint."""
        response = requests.post(
            f"{ML_SERVICE_URL}/predict",
            json=sample_features
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "predicted_class" in data
        assert "predicted_class_name" in data
        assert "probabilities" in data
        assert "model_version" in data
        
        # Verify prediction is valid
        assert data["predicted_class"] in [0, 1, 2]
        assert data["predicted_class_name"] in ["setosa", "versicolor", "virginica"]
        
        # Verify probabilities sum to ~1
        probs = data["probabilities"]
        assert len(probs) == 3
        prob_sum = sum(probs.values())
        assert 0.99 <= prob_sum <= 1.01
    
    def test_batch_prediction(self, sample_features):
        """Test batch prediction endpoint."""
        batch_request = {
            "instances": [
                sample_features,
                {
                    "sepal_length": 6.7,
                    "sepal_width": 3.0,
                    "petal_length": 5.2,
                    "petal_width": 2.3
                },
                {
                    "sepal_length": 5.8,
                    "sepal_width": 2.7,
                    "petal_length": 4.1,
                    "petal_width": 1.0
                }
            ]
        }
        
        response = requests.post(
            f"{ML_SERVICE_URL}/predict/batch",
            json=batch_request
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "predictions" in data
        assert len(data["predictions"]) == 3
        
        for pred in data["predictions"]:
            assert "predicted_class" in pred
            assert "predicted_class_name" in pred
            assert "probabilities" in pred
    
    def test_invalid_features(self):
        """Test prediction with invalid features."""
        invalid_features = {
            "sepal_length": -1.0,  # Negative value
            "sepal_width": 3.5,
            "petal_length": 1.4,
            "petal_width": 0.2
        }
        
        response = requests.post(
            f"{ML_SERVICE_URL}/predict",
            json=invalid_features
        )
        
        assert response.status_code == 422
        assert any(error["loc"][-1] == "sepal_length" for error in response.json()["detail"])
    
    def test_missing_features(self):
        """Test prediction with missing features."""
        incomplete_features = {
            "sepal_length": 5.1,
            "sepal_width": 3.5
            # Missing petal_length and petal_width
        }
        
        response = requests.post(
            f"{ML_SERVICE_URL}/predict",
            json=incomplete_features
        )
        
        assert response.status_code == 422  # Validation error


class TestModelInfo:
    """Test model information endpoints."""
    
    def test_model_info(self):
        """Test model info endpoint."""
        response = requests.get(f"{ML_SERVICE_URL}/model-info")
        
        # May be 503 if model not loaded, 200 if loaded
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "loaded" in data
            assert "model_name" in data


class TestDriftEndpoints:
    """Test drift monitoring endpoints."""
    
    def test_drift_stats(self):
        """Test drift statistics endpoint."""
        response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert "buffer_size" in data
        assert isinstance(data["has_reference"], bool)
        assert data["status"] in {"success", "no_reference", "insufficient_data"}


class TestLoadAndPerformance:
    """Test service under load."""
    
    @pytest.mark.slow
    def test_concurrent_predictions(self):
        """Test multiple concurrent predictions."""
        features = {
            "sepal_length": 5.1,
            "sepal_width": 3.5,
            "petal_length": 1.4,
            "petal_width": 0.2
        }
        
        # Send 10 rapid predictions
        responses = []
        start_time = time.time()
        
        for _ in range(10):
            response = requests.post(
                f"{ML_SERVICE_URL}/predict",
                json=features
            )
            responses.append(response)
        
        end_time = time.time()
        duration = end_time - start_time
        
        # All should succeed
        assert all(r.status_code == 200 for r in responses)
        
        # Should complete in reasonable time (< 5 seconds for 10 requests)
        assert duration < 5.0
        
        print(f"10 predictions completed in {duration:.2f} seconds")


def test_full_workflow():
    """
    Test complete workflow: health check -> prediction -> drift stats.
    """
    # 1. Check health
    health_response = requests.get(f"{ML_SERVICE_URL}/health")
    assert health_response.status_code == 200
    
    # 2. Make prediction
    features = {
        "sepal_length": 5.1,
        "sepal_width": 3.5,
        "petal_length": 1.4,
        "petal_width": 0.2
    }
    
    pred_response = requests.post(
        f"{ML_SERVICE_URL}/predict",
        json=features
    )
    assert pred_response.status_code == 200
    
    # 3. Check drift stats (should have increased buffer)
    drift_response = requests.get(f"{ML_SERVICE_URL}/drift/stats")
    assert drift_response.status_code == 200
    
    drift_data = drift_response.json()
    assert drift_data["buffer_size"] > 0


if __name__ == "__main__":
    # Run with: pytest test_predictions.py -v
    pytest.main([__file__, "-v", "--tb=short"])

