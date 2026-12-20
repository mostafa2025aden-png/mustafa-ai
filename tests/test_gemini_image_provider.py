import base64
import unittest
from unittest.mock import Mock

from gemini_image_provider import generate_gemini_image


class GeminiImageProviderTests(unittest.TestCase):
    def _response(self, status, image_bytes=None):
        response = Mock()
        response.status_code = status
        if image_bytes is not None:
            response.json.return_value = {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "inlineData": {
                                "mimeType": "image/png",
                                "data": base64.b64encode(image_bytes).decode("ascii"),
                            }
                        }]
                    }
                }]
            }
        else:
            response.json.return_value = {}
        return response

    def test_uses_gemini_image_model_and_returns_inline_image_bytes(self):
        expected = b"x" * 2048
        post = Mock(return_value=self._response(200, expected))
        result = generate_gemini_image("editorial technology cover", ["key-a"], post=post)
        self.assertEqual(result, expected)
        args, kwargs = post.call_args
        self.assertIn("gemini-3.1-flash-image:generateContent", args[0])
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], "key-a")
        self.assertEqual(kwargs["json"]["generationConfig"]["responseModalities"], ["TEXT", "IMAGE"])
        self.assertEqual(kwargs["json"]["generationConfig"]["imageConfig"]["aspectRatio"], "16:9")

    def test_rotates_credentials_after_authentication_error(self):
        expected = b"y" * 2048
        post = Mock(side_effect=[self._response(401), self._response(200, expected)])
        result = generate_gemini_image("prompt", ["bad-key", "good-key"], post=post)
        self.assertEqual(result, expected)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "good-key")

    def test_daily_quota_does_not_rotate_keys_for_same_model(self):
        expected = b"z" * 2048
        post = Mock(side_effect=[
            self._response(429),
            self._response(200, expected),
        ])
        result = generate_gemini_image("prompt", ["key-a", "key-b"], post=post)
        self.assertEqual(result, expected)
        self.assertEqual(post.call_count, 2)
        self.assertIn("gemini-2.5-flash-image:generateContent", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "key-a")

    def test_rejects_malformed_or_non_image_payloads(self):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "candidates": [{
                "content": {"parts": [{
                    "inlineData": {"mimeType": "text/plain", "data": base64.b64encode(b"x" * 2048).decode()}
                }]}
            }]
        }
        post = Mock(return_value=response)
        self.assertEqual(generate_gemini_image("prompt", ["key-a"], post=post), b"")


    def test_paid_image_provider_is_opt_in_by_default(self):
        source = ( __import__("pathlib").Path(__file__).resolve().parents[1] / "tools.py").read_text(encoding="utf-8")
        self.assertIn("ENABLE_PAID_GEMINI_IMAGE_GENERATION", source)
        self.assertIn("if not img_bytes and _paid_gemini_image_generation_enabled()", source)

    def test_no_keys_makes_no_provider_request(self):
        post = Mock()
        self.assertEqual(generate_gemini_image("prompt", [], post=post), b"")
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
