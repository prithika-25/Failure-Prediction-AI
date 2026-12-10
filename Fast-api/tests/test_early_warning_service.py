import unittest
from types import SimpleNamespace
from unittest.mock import patch

from early_warning_service import (
    DEFAULT_REGULATORY,
    FEATURES,
    MODEL_PATH,
    classify_risk,
    features_from_risks,
    generate_early_warning,
    rating_from_risk,
)


def _sample_risk_rows(scores=None):
    mapping = scores or {
        "Financial": 60,
        "Market": 50,
        "Technical": 40,
        "Operational": 50,
        "Execution": 50,
    }
    return [
        SimpleNamespace(risk_category=category, risk_score=score)
        for category, score in mapping.items()
    ]


class EarlyWarningServiceTests(unittest.TestCase):
    def test_model_artifact_exists(self):
        self.assertTrue(MODEL_PATH.exists(), f"Missing ML model file: {MODEL_PATH}")

    def test_seven_feature_mapping_matches_model_features(self):
        features = features_from_risks(_sample_risk_rows())

        self.assertEqual(list(features.keys()), FEATURES)
        self.assertEqual(len(features), 7)
        self.assertEqual(features["budget_adequacy"], rating_from_risk(60))
        self.assertEqual(features["market_validation"], rating_from_risk(50))
        self.assertEqual(features["technical_readiness"], rating_from_risk(40))
        self.assertEqual(features["team_experience"], rating_from_risk(50))
        self.assertEqual(features["resource_availability"], rating_from_risk(50))
        self.assertEqual(features["competition_intensity"], rating_from_risk(50, higher_is_riskier=True))
        self.assertEqual(features["regulatory_complexity"], DEFAULT_REGULATORY)

    def test_features_from_risks_rejects_incomplete_categories(self):
        with self.assertRaisesRegex(ValueError, "missing: Execution"):
            features_from_risks(_sample_risk_rows()[:-1])

    def test_classify_risk_boundaries(self):
        self.assertEqual(classify_risk(25), "Low")
        self.assertEqual(classify_risk(50), "Moderate")
        self.assertEqual(classify_risk(75), "High")
        self.assertEqual(classify_risk(75.01), "Critical")

    def test_generate_early_warning_produces_score_drivers_and_explanation(self):
        class FakeLinearModel:
            def predict(self, df):
                # Mirror dataset.csv risk formula on the 7 mapped features
                row = df.iloc[0]
                score = (
                    (5 - row["budget_adequacy"]) / 4 * 20
                    + (5 - row["market_validation"]) / 4 * 20
                    + (5 - row["technical_readiness"]) / 4 * 15
                    + (5 - row["team_experience"]) / 4 * 15
                    + (5 - row["resource_availability"]) / 4 * 10
                    + (row["competition_intensity"] - 1) / 4 * 10
                    + (row["regulatory_complexity"] - 1) / 4 * 10
                )
                return [score]

        bundle = {"model": FakeLinearModel(), "features": FEATURES, "model_name": "linear_regression"}
        with patch("early_warning_service.load_model", return_value=bundle):
            result = generate_early_warning(_sample_risk_rows())

        self.assertIn("risk_score", result)
        self.assertIn("risk_level", result)
        self.assertEqual(list(result["features"].keys()), FEATURES)
        self.assertEqual(len(result["top_factors"]), 3)
        self.assertIn("Biggest drivers:", result["explanation"])


if __name__ == "__main__":
    unittest.main()
