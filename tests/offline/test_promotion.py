"""Registry safety checks. No MLflow server, GCP credentials or network."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ml-pipeline"))
from training.promotion import evaluate_candidate, holdout_id, promote_best_model


NAME = "iris_classifier"
HOLDOUT = holdout_id(np.ones((2, 4)), [0, 1])


def version(number):
    return SimpleNamespace(name=NAME, version=str(number), run_id=f"run-{number}",
                           status="READY")


def run(number, accuracy):
    return SimpleNamespace(
        info=SimpleNamespace(run_id=f"run-{number}", status="FINISHED"),
        data=SimpleNamespace(metrics={"accuracy": accuracy}, params={"holdout_sha256": HOLDOUT}),
    )


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.get_model_version.return_value = version(2)
        self.client.get_latest_versions.return_value = [version(1)]
        self.runs = {"run-1": run(1, .82), "run-2": run(2, .92)}
        self.client.get_run.side_effect = self.runs.__getitem__

    def evaluate(self, threshold=.01):
        return evaluate_candidate(self.client, NAME, "2", "run-2", threshold)

    def test_concurrent_registration_cannot_swap_the_candidate(self):
        decision = self.evaluate()
        self.client.search_model_versions.return_value = [version(3), version(2), version(1)]
        self.runs["run-3"] = run(3, .10)
        self.assertTrue(promote_best_model(self.client, decision))
        self.client.get_model_version.assert_called_with(NAME, "2")
        self.client.transition_model_version_stage.assert_called_once_with(
            name=NAME, version="2", stage="Production", archive_existing_versions=True
        )

    def test_changed_production_aborts(self):
        decision = self.evaluate()
        self.runs["run-3"] = run(3, .86)
        self.client.get_latest_versions.return_value = [version(3)]
        with self.assertRaises(RuntimeError):
            promote_best_model(self.client, decision)
        self.client.transition_model_version_stage.assert_not_called()

    def test_missing_metrics_on_either_side_fail_closed(self):
        for record in self.runs.values():
            for value in [None, float("nan"), -0.01, 1.1, float("inf"), False]:
                with self.subTest(value=value, run=record.info.run_id):
                    old = record.data.metrics
                    record.data.metrics = {} if value is None else {"accuracy": value}
                    with self.assertRaises(ValueError):
                        self.evaluate()
                    record.data.metrics = old
        self.client.transition_model_version_stage.assert_not_called()

    def test_unavailable_registry_is_not_a_first_run(self):
        decision = self.evaluate()
        self.client.get_latest_versions.side_effect = ConnectionError("offline")
        with self.assertRaises(ConnectionError):
            promote_best_model(self.client, decision)
        self.client.transition_model_version_stage.assert_not_called()

    def test_run_identity_is_checked(self):
        self.client.get_model_version.return_value.run_id = "unrelated-run"
        with self.assertRaises(ValueError):
            self.evaluate()

    def test_different_or_missing_validation_data_is_rejected(self):
        for fingerprint in [None, holdout_id(np.ones((2, 4)), [1, 0])]:
            self.runs["run-1"].data.params["holdout_sha256"] = fingerprint
            with self.assertRaises(ValueError):
                self.evaluate()

    def test_exact_threshold_is_not_enough(self):
        self.assertFalse(promote_best_model(self.client, self.evaluate(.10)))
        self.client.transition_model_version_stage.assert_not_called()

    def test_zero_is_real_accuracy(self):
        self.runs["run-1"].data.metrics["accuracy"] = 0
        self.assertEqual(self.evaluate()["baseline"]["accuracy"], 0)

    def test_initial_minimum(self):
        self.client.get_latest_versions.return_value = []
        self.assertTrue(self.evaluate()["promote"])
        self.runs["run-2"].data.metrics["accuracy"] = .79
        self.assertFalse(self.evaluate()["promote"])


if __name__ == "__main__":
    unittest.main()
