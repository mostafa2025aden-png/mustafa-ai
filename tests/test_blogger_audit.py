import os
import unittest
from unittest.mock import Mock, patch

from blogger_audit import analyze_blogger_posts, blogger_audit, confirmed_blogger_action, format_blogger_audit_report


class BloggerAuditTests(unittest.TestCase):
    def test_detects_duplicates_and_common_seo_issues(self):
        posts = [
            {"id": "1", "title": "عنوان عربي طويل بما يكفي لاختبار السيو", "labels": ["تقنية"],
             "content": "<h2>قسم</h2><p>" + ("كلمة " * 310) + "</p><img src='a.jpg' alt='صورة'>"},
            {"id": "2", "title": "عنوان عربي طويل بما يكفي لاختبار السيو", "labels": [],
             "content": "<p>مقال قصير</p><img src='b.jpg'>"},
        ]
        report = analyze_blogger_posts(posts)
        self.assertEqual(report["total"], 2)
        self.assertEqual(len(report["duplicates"]), 1)
        self.assertEqual(len(report["issues"]["محتوى أقل من 300 كلمة"]), 1)
        self.assertEqual(len(report["issues"]["بدون تصنيفات"]), 1)
        self.assertEqual(len(report["issues"]["بدون عنوان فرعي H2"]), 1)
        self.assertEqual(len(report["issues"]["صور بلا نص بديل ALT"]), 1)

    def test_empty_posts_report_is_safe(self):
        report = analyze_blogger_posts([])
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["average_words"], 0)
        self.assertIn("عدد المقالات", format_blogger_audit_report([]))

    @patch.dict(os.environ, {"BLOG_ID": "test-blog"}, clear=True)
    def test_fetches_all_pages_before_reporting(self):
        first = Mock(status_code=200)
        first.json.return_value = {"items": [{"id": "1", "title": "مقال أول طويل للاختبار", "content": "<h2>عنوان</h2>"}], "nextPageToken": "next"}
        second = Mock(status_code=200)
        second.json.return_value = {"items": [{"id": "2", "title": "مقال ثان طويل للاختبار", "content": "<h2>عنوان</h2>"}]}
        with patch("blogger_audit.requests.get", side_effect=[first, second]) as get:
            report = blogger_audit(lambda: ("token", None))
        self.assertIn("عدد المقالات التي جرى جلبها وتحليل محتواها: 2", report)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.kwargs["params"]["pageToken"], "next")

    def test_confirms_only_matching_successful_blogger_operation(self):
        media = {"tool_results": [
            {"tool": "blogger_manager_bot", "action": "list", "result": "تم جلب المقالات"},
            {"tool": "blogger_manager_bot", "action": "update", "result": "تم تعديل المقال بنجاح! الرابط: https://example.com/post"},
        ]}
        self.assertEqual(confirmed_blogger_action(media, "update"), media["tool_results"][1]["result"])
        self.assertEqual(confirmed_blogger_action(media, "post"), "")

    def test_does_not_accept_model_text_as_publish_confirmation(self):
        media = {"reply": "تم النشر بنجاح"}
        self.assertEqual(confirmed_blogger_action(media, "post"), "")

    def test_ignores_script_and_style_text(self):
        content = "<script>" + ("hidden " * 500) + "</script><style>fake</style><p>قصير</p><h2>عنوان</h2>"
        report = analyze_blogger_posts([{
            "title": "عنوان تجريبي طويل لاختبار استبعاد النص البرمجي",
            "labels": ["اختبار"],
            "content": content,
        }])
        self.assertEqual(report["total_words"], 2)


if __name__ == "__main__":
    unittest.main()
