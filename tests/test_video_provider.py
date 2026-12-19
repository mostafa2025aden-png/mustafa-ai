import unittest
from unittest.mock import Mock, patch

from video_provider import generate_cloudflare_video


class CloudflareVideoProviderTests(unittest.TestCase):
    @patch("video_provider.requests.post")
    def test_sends_real_video_request_and_returns_https_video(self, post):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "state": "Completed",
            "result": {"video": "https://cdn.example/video.mp4"},
        }
        post.return_value = response

        url = generate_cloudflare_video(
            "مرحباً بكم في هذا الشرح التقني",
            "A cinematic technology explainer",
            "account-123",
            "secret-token",
        )

        self.assertEqual(url, "https://cdn.example/video.mp4")
        args = post.call_args.kwargs
        self.assertEqual(args["json"]["model"], "xai/grok-imagine-video")
        self.assertEqual(args["json"]["input"]["resolution"], "720p")
        self.assertIn("مرحباً بكم", args["json"]["input"]["prompt"])
        self.assertEqual(args["json"]["input"]["aspect_ratio"], "16:9")

    @patch("video_provider.requests.post")
    def test_rejects_non_https_provider_video_url(self, post):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "state": "Completed",
            "result": {"video": "http://unsafe.example/video.mp4"},
        }
        post.return_value = response

        with self.assertRaisesRegex(RuntimeError, "valid HTTPS"):
            generate_cloudflare_video("نص", "visual prompt", "account", "token")

    @patch("video_provider.requests.post")
    def test_does_not_leak_provider_error_body(self, post):
        response = Mock()
        response.status_code = 402
        response.text = "private provider response"
        post.return_value = response

        with self.assertRaisesRegex(RuntimeError, "HTTP 402") as caught:
            generate_cloudflare_video("نص", "visual prompt", "account", "token")
        self.assertNotIn("private provider response", str(caught.exception))

    @patch("video_provider.requests.post")
    def test_uses_lower_cost_480p_when_explicitly_selected(self, post):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "state": "Completed",
            "result": {"video": "https://cdn.example/video.mp4"},
        }
        post.return_value = response

        generate_cloudflare_video("نص", "visual prompt", "account", "token", resolution="480p")
        self.assertEqual(post.call_args.kwargs["json"]["input"]["resolution"], "480p")


if __name__ == "__main__":
    unittest.main()
