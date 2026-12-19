import unittest

from provider_errors import gemini_failure_message


class GeminiFailureMessageTests(unittest.TestCase):
    def test_quota_error_is_explicit_and_actionable(self):
        message = gemini_failure_message(["429 RESOURCE_EXHAUSTED quota exceeded"])
        self.assertIn("حصة Gemini API", message)
        self.assertIn("لم أغيّر الفوترة", message)

    def test_auth_error_does_not_expose_credentials(self):
        message = gemini_failure_message(["403 API key not valid"])
        self.assertIn("صلاحية المفتاح", message)
        self.assertNotIn("secret", message.lower())

    def test_missing_model_is_reported(self):
        message = gemini_failure_message(["404 NOT_FOUND"])
        self.assertIn("غير متاح", message)

    def test_generic_error_does_not_claim_success(self):
        message = gemini_failure_message(["connection timeout"])
        self.assertIn("لم يتم تأكيد تنفيذ الطلب", message)


if __name__ == "__main__":
    unittest.main()
