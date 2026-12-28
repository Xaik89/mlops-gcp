"""Exercise the FastAPI contract without the registry, Kafka or Evidently backend."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml-service"))
STUBS = {key: MagicMock() for key in (
    "mlflow", "mlflow.tracking", "mlflow.sklearn", "app.kafka_producer",
    "evidently", "evidently.report", "evidently.metric_preset",
    "evidently.test_suite", "evidently.tests",
)}
with patch.dict(sys.modules, STUBS):
    from app.main import app, model_loader
    from app import evidently_collector as collector


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        collector._prediction_buffer.clear()
        collector._reference_data = None
        model_loader.model = None
        model_loader.model_version = None
        model_loader.client = MagicMock()
        self.load = STUBS["mlflow"].sklearn.load_model
        self.load.reset_mock(side_effect=True)

    def test_bad_feature_is_rejected_before_inference(self):
        response = self.client.post("/predict", json={
            "sepal_length": -1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": .2
        })
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"][0]["loc"][-1], "sepal_length")
        self.load.assert_not_called()

    def test_drift_includes_buffer_metadata(self):
        for expected_size in (0, 1, 30):
            while len(collector._prediction_buffer) < expected_size:
                collector.add_prediction({"sepal_length": 5.1})
            response = self.client.get("/drift/stats")
            self.assertEqual(response.status_code, 200)
            stats = response.json()
            self.assertEqual(stats["buffer_size"], expected_size)
            self.assertFalse(stats["has_reference"])
            self.assertEqual(stats["status"], "insufficient_data" if expected_size < 30 else "no_reference")

    def test_missing_stage_never_falls_back_to_latest(self):
        model_loader.client.get_latest_versions.return_value = []
        with self.assertRaises(ValueError):
            model_loader.load_model()
        self.load.assert_not_called()

    def test_failed_reload_preserves_identity(self):
        version = SimpleNamespace(name=model_loader.model_name, version="2", run_id="run-2",
                                  current_stage=model_loader.model_stage, status="READY")
        model_loader.client.get_latest_versions.return_value = [version]
        previous = model_loader.load_model()
        self.load.assert_called_once_with(f"models:/{version.name}/2")
        version.version, version.run_id = "3", "run-3"
        self.load.side_effect = OSError("not available")
        with self.assertRaises(OSError):
            model_loader.load_model()
        self.assertIs(model_loader.model, previous)
        self.assertEqual(model_loader.get_model_info()["run_id"], "run-2")
        self.assertEqual(model_loader.get_model_info()["model_version"], "2")
        self.assertEqual(self.load.call_count, 2)
