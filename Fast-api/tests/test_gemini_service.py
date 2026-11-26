import os
import unittest
from unittest.mock import patch

from gemini_service import get_gemini_client


class GeminiServiceTests(unittest.TestCase):
    def test_client_requires_gemini_api_key_when_called(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY is not configured"):
                get_gemini_client()

    def test_client_uses_configured_gemini_api_key(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}, clear=False), patch(
            "gemini_service.genai.Client"
        ) as mocked_client:
            result = get_gemini_client()

        mocked_client.assert_called_once_with(api_key="test-key")
        self.assertIs(result, mocked_client.return_value)


if __name__ == "__main__":
    unittest.main()
