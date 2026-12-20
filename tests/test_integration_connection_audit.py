import unittest

from integration_status import integration_credential_status
from tools import gsc_inspector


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

    def test_sitemap_submission_is_blocked_in_safe_mode(self):
        self.assertIn("تم إيقاف إرسال خريطة الموقع", gsc_inspector("sitemap"))


if __name__ == "__main__":
    unittest.main()
