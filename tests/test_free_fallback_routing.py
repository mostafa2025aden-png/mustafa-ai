import unittest
from unittest.mock import patch

import agent_adk


class FreeFallbackRoutingTests(unittest.TestCase):
    def test_quota_error_uses_free_router_and_skips_legacy_gemini(self):
        old_calls = []
        with patch("agent_adk.run_adk_chat", return_value={"error": "429 RESOURCE_EXHAUSTED quota exceeded"}), patch(
            "free_model_fallback.run_free_text_fallback",
            return_value={"reply": "إجابة احتياطية", "provider": "openrouter_free"},
        ):
            reply, media = agent_adk.chat_with_fallback(
                "اشرح الموضوع",
                lambda *args, **kwargs: old_calls.append(args) or ("legacy", {}),
                "مصطفى",
                "ذاكرة",
                "سياق",
                source="unit_test",
            )
        self.assertIn("إجابة احتياطية", reply)
        self.assertIn("OpenRouter Free", reply)
        self.assertEqual(media, {})
        self.assertEqual(old_calls, [])

    def test_missing_gemini_key_can_use_free_router(self):
        with patch("agent_adk.run_adk_chat", return_value={"error": "لم يتم ضبط أي مفتاح Gemini API في متغيرات البيئة."}), patch(
            "free_model_fallback.run_free_text_fallback",
            return_value={"reply": "رد مجاني", "provider": "openrouter_free"},
        ):
            reply, _ = agent_adk.chat_with_fallback(
                "مرحبا", lambda *a, **k: ("legacy", {}), "مصطفى", "", "", source="unit_test"
            )
        self.assertIn("رد مجاني", reply)

    def test_router_failure_after_quota_does_not_retry_legacy(self):
        old_calls = []
        with patch("agent_adk.run_adk_chat", return_value={"error": "429 RESOURCE_EXHAUSTED"}), patch(
            "free_model_fallback.run_free_text_fallback",
            return_value={"error": "OPENROUTER_API_KEY is not configured."},
        ):
            reply, _ = agent_adk.chat_with_fallback(
                "مرحبا",
                lambda *a, **k: old_calls.append(a) or ("legacy", {}),
                "مصطفى",
                "",
                "",
                source="unit_test",
            )
        self.assertIn("تعذر استخدام النموذج الاحتياطي المجاني", reply)
        self.assertEqual(old_calls, [])


if __name__ == "__main__":
    unittest.main()
