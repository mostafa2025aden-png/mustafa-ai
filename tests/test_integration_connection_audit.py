import unittest

from integration_status import integration_credential_status
from pathlib import Path


class IntegrationCredentialStatusTests(unittest.TestCase):
    def test_reports_only_presence_not_secret_values(self):
        env = {"GITHUB_TOKEN": "private-gh-token", "BLOGGER_CLIENT_ID": "id",
               "BLOGGER_CLIENT_SECRET": "private-client-secret", "BLOGGER_REFRESH_TOKEN": "private-refresh",
               "BLOG_ID": "blog-id", "GOOGLE_BRIDGE_URL": "https://example.test/bridge",
               "GOOGLE_BRIDGE_SECRET": "private-bridge-secret"}
        result = integration_credential_status(env)
        self.assertEqual(result["github"]["status"], "credentials_present")
        self.assertEqual(result["blogger"]["status"], "credentials_present")
        self.assertEqual(result["gmail"]["status"], "credentials_present")
        self.assertEqual(result["google_drive"]["status"], "credentials_present")
        for secret in ("private-gh-token", "private-client-secret", "private-refresh", "private-bridge-secret"):
            self.assertNotIn(secret, repr(result))

    def test_partial_configuration_is_incomplete(self):
        result = integration_credential_status({"TELEGRAM_BOT_TOKEN": "private"})
        self.assertEqual(result["telegram"]["status"], "incomplete")
        self.assertEqual(result["openrouter"]["status"], "not_configured")

    def test_paid_features_are_off_by_default(self):
        result = integration_credential_status({})
        self.assertFalse(result["paid_gemini_image_generation_enabled"])
        self.assertFalse(result["cloudflare"]["paid_video_enabled"])

    def test_paid_features_require_explicit_opt_in(self):
        result = integration_credential_status({
            "ENABLE_PAID_GEMINI_IMAGE_GENERATION": "true",
            "ENABLE_CLOUDFLARE_VIDEO": "yes"})
        self.assertTrue(result["paid_gemini_image_generation_enabled"])
        self.assertTrue(result["cloudflare"]["paid_video_enabled"])

    def test_search_console_credentials_are_not_misrepresented_as_live_access(self):
        result = integration_credential_status({
            "BLOGGER_CLIENT_ID": "id", "BLOGGER_CLIENT_SECRET": "secret",
            "BLOGGER_REFRESH_TOKEN": "refresh"})
        self.assertEqual(result["search_console"]["status"], "credentials_present")
        self.assertIn("يلزم اختبار قراءة فعلي", result["search_console"]["note"])

    def test_sitemap_submission_is_blocked_before_token_access(self):
        source = Path("tools.py").read_text(encoding="utf-8")
        start = source.index('def gsc_inspector(action, page_url=""):')
        end = source.index("def _find_render_service_id", start)
        function_source = source[start:end]
        guard = function_source.index('if action == "sitemap":')
        token_access = function_source.index("_get_blogger_token()")
        self.assertLess(guard, token_access)
        self.assertIn("تم إيقاف إرسال خريطة الموقع", function_source)


if __name__ == "__main__":
    unittest.main()
