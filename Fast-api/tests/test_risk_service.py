import json
import os
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from risk_service import (
    DEFAULT_OPENROUTER_MODEL,
    OPENROUTER_CHAT_COMPLETIONS_URL,
    RISK_CATEGORIES,
    RiskAnalysisError,
    _risk_band,
    _validate_risk_response,
    generate_risk_assessment,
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


def example_project():
    return SimpleNamespace(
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

    def test_generate_risk_assessment_uses_gemini(self):
        content = json.dumps({"risks": valid_categories([10, 20, 30, 40, 50])})
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = SimpleNamespace(text=content)

        env = {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"}
        with patch.dict(os.environ, env, clear=False), patch(
            "risk_service.genai.Client", return_value=fake_client
        ) as mocked_client:
            result = generate_risk_assessment(example_project())

        mocked_client.assert_called_once_with(api_key="test-key")
        call = fake_client.models.generate_content.call_args.kwargs
        self.assertEqual(call["model"], "test-model")
        self.assertEqual(call["config"]["temperature"], 0.1)
        self.assertEqual(result["overall_risk_score"], 30)

    def test_generate_risk_assessment_uses_gemini_fallback_on_503(self):
        content = json.dumps({"risks": valid_categories([10, 20, 30, 40, 50])})

        def fake_generate_content(model, contents, config):
            if model == "gemini-3.8-flash":
                raise RuntimeError("503 UNAVAILABLE")
            return SimpleNamespace(text=content)

        fake_client = MagicMock()
        fake_client.models.generate_content.side_effect = fake_generate_content

        env = {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "gemini-3.8-flash"}
        with patch.dict(os.environ, env, clear=False), patch(
            "risk_service.genai.Client", return_value=fake_client
        ):
            result = generate_risk_assessment(example_project())

        called_models = [call.kwargs["model"] for call in fake_client.models.generate_content.call_args_list]
        self.assertEqual(called_models[:2], ["gemini-3.8-flash", "gemini-3.5-flash-lite"])
        self.assertEqual(result["overall_risk_score"], 30)

    def test_generate_risk_assessment_uses_openrouter_chat_completions(self):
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
            result = generate_risk_assessment(example_project())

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

    def test_generate_risk_assessment_wraps_gemini_errors(self):
        fake_client = MagicMock()
        fake_client.models.generate_content.side_effect = RuntimeError("503 UNAVAILABLE")

        env = {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"}
        with patch.dict(os.environ, env, clear=False), patch(
            "risk_service.genai.Client", return_value=fake_client
        ):
            with self.assertRaisesRegex(RiskAnalysisError, "Gemini risk assessment failed"):
                generate_risk_assessment(example_project())

    def test_generate_risk_assessment_rejects_empty_gemini_response(self):
        fake_client = MagicMock()
        fake_client.models.generate_content.return_value = SimpleNamespace(text="   ")

        env = {"OPENROUTER_API_KEY": "", "GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"}
        with patch.dict(os.environ, env, clear=False), patch(
            "risk_service.genai.Client", return_value=fake_client
        ):
            with self.assertRaisesRegex(RiskAnalysisError, "empty or unexpected response"):
                generate_risk_assessment(example_project())

    def test_generate_risk_assessment_wraps_openrouter_http_errors(self):
        error_body = BytesIO(json.dumps({"error": {"message": "Unauthorized"}}).encode("utf-8"))
        http_err = HTTPError(OPENROUTER_CHAT_COMPLETIONS_URL, 401, "Unauthorized", {}, error_body)

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "bad-key"}, clear=False), patch(
            "risk_service.urlopen", side_effect=http_err
        ):
            with self.assertRaisesRegex(RiskAnalysisError, "OpenRouter risk assessment failed"):
                generate_risk_assessment(example_project())


if __name__ == "__main__":
    unittest.main()
