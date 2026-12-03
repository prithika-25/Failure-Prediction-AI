import json
import os
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from risk_service import (
    DEFAULT_OPENROUTER_MODEL,
    OPENROUTER_CHAT_COMPLETIONS_URL,
    RISK_CATEGORIES,
    RiskAnalysisError,
    _risk_band,
    generate_risk_assessment,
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

    def test_generate_risk_assessment_uses_openrouter_chat_completions(self):
        project = SimpleNamespace(
            project_name="Example",
            project_type="Startup",
            industry="Technology",
            business_model="Subscription",
            target_market="Small businesses",
            budget=10000,
            description="A test project",
            objectives="Validate the concept",
            competitors="Example competitor",
        )
        content = json.dumps({"risks": valid_categories([10, 20, 30, 40, 50])})
        response_body = json.dumps({
            "choices": [{"message": {"content": content}}],
        }).encode("utf-8")
        fake_response = BytesIO(response_body)
        fake_response.__enter__ = lambda self: self
        fake_response.__exit__ = lambda self, exc_type, exc, traceback: False

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=False), patch(
            "risk_service.urlopen", return_value=fake_response
        ) as mocked_urlopen:
            result = generate_risk_assessment(project)

        request = mocked_urlopen.call_args.args[0]
        request_payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, OPENROUTER_CHAT_COMPLETIONS_URL)
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request_payload["model"], DEFAULT_OPENROUTER_MODEL)
        self.assertEqual(request_payload["temperature"], 0.1)
        self.assertEqual(result["overall_risk_score"], 30)

    def test_generate_risk_assessment_requires_a_provider_key(self):
        project = SimpleNamespace()
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaisesRegex(RiskAnalysisError, "OPENROUTER_API_KEY or GEMINI_API_KEY"):
                generate_risk_assessment(project)


if __name__ == "__main__":
    unittest.main()
