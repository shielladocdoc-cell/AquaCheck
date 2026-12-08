"""Local smoke tests for the exported AquaCheck ensemble and Flask endpoints."""

import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import app as aquacheck


class HybridIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = aquacheck.app.test_client()
        cls.sample = {
            "pH": 7.2,
            "Temperature_C": 20.0,
            "DO_mg_L": 6.5,
            "EC_uS_cm": 400.0,
            "Nitrate_as_N_mg_L": 0.3,
            "Turbidity": 2.0,
            "BOD_mg_L": 2.0,
        }

    def test_exported_model_loaded_and_returns_normalized_probabilities(self):
        self.assertIsNotNone(aquacheck.model, "All artifacts should load successfully.")
        self.assertEqual(aquacheck.model.classes_, ["Good", "Moderate", "Poor"])
        self.assertEqual((aquacheck.model.rf_weight, aquacheck.model.nn_weight), (0.5, 0.5))
        features = self.sample.copy()
        temperature = features["Temperature_C"]
        solubility = 14.652 - 0.41022 * temperature + 0.007991 * temperature**2 - 0.000077774 * temperature**3
        features["Estimated_DO_Solubility"] = solubility
        features["Estimated_DO_Saturation"] = features["DO_mg_L"] / solubility * 100
        frame = pd.DataFrame([features], columns=aquacheck.MODEL_FEATURES)
        probabilities = aquacheck.model.predict_proba(frame)
        self.assertEqual(probabilities.shape, (1, 3))
        self.assertTrue(np.isfinite(probabilities).all())
        self.assertTrue((probabilities >= 0).all())
        np.testing.assert_allclose(probabilities.sum(axis=1), [1.0], atol=1e-7)

    def test_valid_prediction_endpoint_returns_only_predicted_confidence(self):
        response = self.client.post("/predict", json=self.sample)
        self.assertEqual(response.status_code, 200, response.get_json())
        result = response.get_json()
        self.assertIn(result["prediction"], aquacheck.CLASS_ORDER)
        self.assertGreaterEqual(result["confidence_percent"], 0)
        self.assertLessEqual(result["confidence_percent"], 100)
        self.assertIn("model_accuracy_percent", result)
        self.assertNotIn("class_probabilities", result)

    def test_input_validation_rejects_missing_and_out_of_range_fields(self):
        incomplete = dict(self.sample)
        incomplete.pop("DO_mg_L")
        self.assertEqual(self.client.post("/predict", json=incomplete).status_code, 400)
        invalid = dict(self.sample, pH=15)
        self.assertEqual(self.client.post("/predict", json=invalid).status_code, 400)

    def test_dashboard_uses_exported_metrics_split_and_confusion_matrix(self):
        with patch.object(aquacheck, "model", None):
            response = self.client.get("/api/dashboard")
            self.assertEqual(self.client.post("/predict", json=self.sample).status_code, 503)
        self.assertEqual(response.status_code, 200, response.get_json())
        result = response.get_json()
        self.assertEqual(result["model_status"], "unavailable")
        self.assertEqual(result["total_observations"], 10243)
        self.assertCountEqual(result["averages"], aquacheck.FEATURES)
        self.assertCountEqual(result["available_record_counts"], aquacheck.FEATURES)
        metadata = aquacheck.load_metadata()
        raw_metrics = metadata["metrics"]
        self.assertEqual(result["model_performance"]["accuracy_percent"], raw_metrics["Accuracy (%)"])
        self.assertEqual(result["model_performance"]["poor_to_good_count"], raw_metrics["Poor to Good"])
        self.assertIn(raw_metrics, result["performance_comparison"])
        self.assertEqual(result["dataset_split"]["training"], 8184)
        self.assertEqual(result["dataset_split"]["testing"], 2059)
        self.assertEqual(result["dataset_split"]["international_pretraining"], 354)
        self.assertEqual(result["confusion_matrix"]["values"], [
            [1311, 65, 6], [36, 297, 30], [6, 29, 279]
        ])
        self.assertEqual(len(result["performance_comparison"]), 4)

        with patch.object(aquacheck, "dataset", None):
            partial = self.client.get("/api/dashboard").get_json()
        self.assertIsNone(partial["averages"])
        self.assertEqual(partial["model_performance"], result["model_performance"])
        self.assertEqual(partial["dataset_split"], result["dataset_split"])

    def test_research_history_endpoint_still_works(self):
        response = self.client.get("/api/history?page=1&per_page=1")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["per_page"], 1)
        self.assertEqual(len(response.get_json()["items"]), 1)


if __name__ == "__main__":
    unittest.main()
