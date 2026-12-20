import os
import unittest
from unittest.mock import patch, Mock

from free_model_fallback import run_free_text_fallback


class FreeModelFallbackTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_key_does_not_call_provider(self):
        with patch("free_model_fallback.requests.post") as post:
            result = run_free_text_fallback("مرحبا")
        self.assertIn("not configured", result["error"])
        post.assert_not_called()

    @patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=True)
    def test_uses_free_router_and_returns_text(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "model": "provider/test-free",
            "choices": [{"message": {"content": "أهلاً بك"}}],
        }
        with patch("free_model_fallback.requests.post", return_value=response) as post:
            result = run_free_text_fallback("مرحبا", mems="تفضيل عربي")
        self.assertEqual(result["reply"], "أهلاً بك")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "openrouter/free")
        self.assertIn("تفضيل عربي", payload["messages"][0]["content"])
        self.assertEqual(post.call_args.kwargs["timeout"], (10, 45))

    @patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"}, clear=True)
    def test_provider_error_is_reported_without_secret(self):
        response = Mock()
        response.status_code = 429
        with patch("free_model_fallback.requests.post", return_value=response):
            result = run_free_text_fallback("مرحبا")
        self.assertIn("429", result["error"])
        self.assertNotIn("test-key", result["error"])


if __name__ == "__main__":
    unittest.main()
