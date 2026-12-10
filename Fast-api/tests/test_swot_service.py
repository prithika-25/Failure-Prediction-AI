import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from gemini_service import _retryable_model_error, generate_json
from swot_service import generate_swot


class SwotServiceTests(unittest.TestCase):
    def test_generate_swot_normalizes_quadrants(self):
        project = SimpleNamespace(
            project_name="MediConnect",
            project_type="Startup",
            industry="Healthcare",
            business_model="SaaS",
            target_market="Small clinics",
            budget=50000,
            description="Appointment platform",
            objectives="Reduce missed appointments",
            competitors="Clinic software",
        )
        payload = {
            "strengths": ["Clear clinic workflow"],
            "weaknesses": [{"text": "Limited budget"}],
            "opportunities": "Clinics still book by phone",
            "threats": ["Established clinic software"],
        }
        with patch("swot_service.generate_json", return_value=payload):
            swot = generate_swot(project, None)

        self.assertEqual(swot["weaknesses"], ["Limited budget"])
        self.assertEqual(swot["opportunities"], ["Clinics still book by phone"])
        self.assertEqual(len(swot["strengths"]), 1)

    def test_generate_json_falls_back_when_first_model_is_unavailable(self):
        class Response:
            text = '{"ok": true}'

        class Models:
            def generate_content(self, model, contents, config):
                if model == "gemini-3.8-flash":
                    raise RuntimeError("503 UNAVAILABLE high demand")
                return Response()

        class Client:
            models = Models()

        with patch.dict(os.environ, {"GEMINI_MODEL": "gemini-3.8-flash", "GEMINI_API_KEY": "test-key"}, clear=False), patch(
            "gemini_service.get_gemini_client", return_value=Client()
        ):
            self.assertEqual(generate_json("prompt"), {"ok": True})

    def test_overloaded_model_error_is_retryable(self):
        self.assertTrue(_retryable_model_error(RuntimeError("503 UNAVAILABLE")))
        self.assertFalse(_retryable_model_error(ValueError("GEMINI_API_KEY is not configured.")))


if __name__ == "__main__":
    unittest.main()
