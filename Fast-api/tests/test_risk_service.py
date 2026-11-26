import json
import unittest

from risk_service import (
    RISK_CATEGORIES,
    RiskAnalysisError,
    _risk_band,
    _validate_risk_response,
    summarize_risk_assessment,
)


def valid_categories(scores=None):
    scores = scores or [20, 40, 60, 80, 100]
    return [
        {
            "category": category,
            "score": score,
            "description": f"{category} risk needs review.",
        }
        for category, score in zip(RISK_CATEGORIES, scores)
    ]


class RiskServiceTests(unittest.TestCase):
    def test_risk_bands_use_shared_boundaries(self):
        self.assertEqual(_risk_band(39), "Low")
        self.assertEqual(_risk_band(40), "Medium")
        self.assertEqual(_risk_band(69), "Medium")
        self.assertEqual(_risk_band(70), "High")

    def test_summary_computes_equal_weight_score_and_success_estimate(self):
        result = summarize_risk_assessment(valid_categories())

        self.assertEqual(result["overall_risk_score"], 60)
        self.assertEqual(result["risk_level"], "Medium")
        self.assertEqual(result["success_probability"], 40)
        self.assertEqual(result["success_label"], "Medium")

    def test_summary_returns_top_three_risks_in_stable_order(self):
        result = summarize_risk_assessment(valid_categories([90, 90, 60, 30, 20]))

        self.assertEqual(
            [factor["category"] for factor in result["key_risk_factors"]],
            ["Financial", "Market", "Technical"],
        )

    def test_validation_rejects_missing_or_duplicate_categories(self):
        categories = valid_categories()
        with self.assertRaises(RiskAnalysisError):
            _validate_risk_response(json.dumps({"risks": categories[:-1]}))

        duplicate = categories[:-1] + [dict(categories[0])]
        with self.assertRaises(RiskAnalysisError):
            _validate_risk_response(json.dumps({"risks": duplicate}))

    def test_validation_rejects_invalid_scores(self):
        for invalid_score in (-1, 101, True, 50.5):
            categories = valid_categories()
            categories[0]["score"] = invalid_score
            with self.subTest(score=invalid_score):
                with self.assertRaises(RiskAnalysisError):
                    _validate_risk_response(json.dumps({"risks": categories}))

    def test_summary_rejects_invalid_saved_scores(self):
        categories = valid_categories()
        categories[0]["score"] = 101
        with self.assertRaises(RiskAnalysisError):
            summarize_risk_assessment(categories)


if __name__ == "__main__":
    unittest.main()
