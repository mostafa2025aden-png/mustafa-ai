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


    def test_structured_tool_success_is_verified_from_json_text(self):
        import json
        payload = json.dumps({
            "tool": "run_python_code",
            "success": True,
            "status": "success",
            "summary": "انتهى التنفيذ.",
            "result": "50005000",
        }, ensure_ascii=False)
        result = _tool_result_evidence(payload)
        self.assertEqual(result["status"], "verified_success")
        self.assertEqual(result["summary"], "انتهى التنفيذ.")

    def test_structured_tool_name_must_match_invoked_tool(self):
        import json
        payload = json.dumps({
            "tool": "manage_blogger",
            "success": True,
            "status": "success",
            "summary": "تم النشر.",
            "result": "private result",
        }, ensure_ascii=False)
        result = _tool_result_evidence(payload, expected_tool="search_web")
        self.assertEqual(result["status"], "error")
        self.assertIn("لا يطابق", result["summary"])
        self.assertNotIn("private result", result["summary"])

    def test_structured_tool_name_match_can_be_verified(self):
        import json
        payload = json.dumps({
            "tool": "search_web",
            "success": True,
            "status": "success",
            "summary": "أعيدت نتائج بحث.",
            "result": "private result",
        }, ensure_ascii=False)
        result = _tool_result_evidence(payload, expected_tool="search_web")
        self.assertEqual(result["status"], "verified_success")

    def test_structured_tool_failure_is_error(self):
        import json
        payload = json.dumps({
            "tool": "open_url",
            "success": False,
            "status": "error",
            "summary": "لم يُستخرج محتوى كافٍ.",
            "result": "private page detail",
        }, ensure_ascii=False)
        result = _tool_result_evidence(payload)
        self.assertEqual(result["status"], "error")
        self.assertNotIn("private page detail", result["summary"])

    def test_plain_json_without_tool_envelope_stays_unverified(self):
        result = _tool_result_evidence('{"count": 3, "items": ["a"]}')
        self.assertEqual(result["status"], "returned_unverified")


    def test_tool_trace_requires_one_verified_result_per_call(self):
        from agent_adk import _tool_trace_outcome
        calls = [{"tool": "search_web"}, {"tool": "open_url"}]
        good = [
            {"status": "verified_success"},
            {"status": "verified_success"},
        ]
        self.assertEqual(_tool_trace_outcome(calls, good), "verified_success")
        self.assertEqual(_tool_trace_outcome(calls, good[:1]), "incomplete")
        self.assertEqual(
            _tool_trace_outcome(calls, [{"status": "verified_success"}, {"status": "error"}]),
            "failed",
        )
        self.assertEqual(
            _tool_trace_outcome(calls, [{"status": "verified_success"}, {"status": "returned_unverified"}]),
            "unverified",
        )
        self.assertEqual(_tool_trace_outcome(calls, good + good[:1]), "mismatch")


    def test_tool_trace_rejects_mismatched_tool_name_or_call_id(self):
        from agent_adk import _tool_trace_outcome
        self.assertEqual(
            _tool_trace_outcome(
                [{"tool": "search_web", "call_id": "call-1"}],
                [{"tool": "open_url", "call_id": "call-1", "status": "verified_success"}],
            ),
            "mismatch",
        )
        self.assertEqual(
            _tool_trace_outcome(
                [{"tool": "search_web", "call_id": "call-1"}],
                [{"tool": "search_web", "call_id": "call-2", "status": "verified_success"}],
            ),
            "mismatch",
        )

    def test_function_response_object_is_supported(self):
        result = _tool_result_evidence(SimpleNamespace(response={"count": 3}))
        self.assertEqual(result["status"], "returned_unverified")


if __name__ == "__main__":
    unittest.main()
