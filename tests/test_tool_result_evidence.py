import unittest
from types import SimpleNamespace

from agent_adk import _tool_result_evidence


class ToolResultEvidenceTests(unittest.TestCase):
    def test_missing_response_is_not_success(self):
        self.assertEqual(_tool_result_evidence(None)["status"], "missing")

    def test_error_response_is_failed_without_exposing_error_payload(self):
        result = _tool_result_evidence({"error": "private diagnostic content"})
        self.assertEqual(result["status"], "error")
        self.assertNotIn("private diagnostic", result["summary"])

    def test_plain_data_is_returned_but_not_verified_success(self):
        result = _tool_result_evidence({"posts": 12})
        self.assertEqual(result["status"], "returned_unverified")
        self.assertIn("posts", result["summary"])

    def test_explicit_success_schema_is_verified(self):
        result = _tool_result_evidence({"success": True, "result": "private result"})
        self.assertEqual(result["status"], "verified_success")
        self.assertNotIn("private result", result["summary"])

    def test_textual_failure_is_failed_without_echoing_content(self):
        result = _tool_result_evidence("تعذر جلب قائمة المقالات: private detail")
        self.assertEqual(result["status"], "error")
        self.assertNotIn("private detail", result["summary"])

    def test_function_response_object_is_supported(self):
        result = _tool_result_evidence(SimpleNamespace(response={"count": 3}))
        self.assertEqual(result["status"], "returned_unverified")


if __name__ == "__main__":
    unittest.main()
