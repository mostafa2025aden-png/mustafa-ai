import ast
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class QuickActionOutcomeValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_quick_action_result_ok"
        )
        isolated = ast.Module(body=[function], type_ignores=[])
        namespace = {"re": re}
        exec(compile(ast.fix_missing_locations(isolated), "app.py", "exec"), namespace)
        cls.check = staticmethod(namespace["_quick_action_result_ok"])

    def test_search_requires_a_real_link(self):
        self.assertTrue(self.check("live_search_bot", "نتيجة بحث موثوقة https://example.com/article"))
        self.assertFalse(self.check("live_search_bot", "تم البحث بنجاح، لا توجد تفاصيل."))

    def test_url_reader_requires_extracted_content(self):
        self.assertFalse(self.check("url_reader_bot", "عنوان صفحة فقط"))
        self.assertTrue(self.check("url_reader_bot", "محتوى صفحة " + ("شرح مفصل " * 80)))

    def test_search_console_requires_known_success_evidence(self):
        self.assertTrue(self.check("gsc_inspector:analytics", "أبرز الكلمات المفتاحية وأداء البحث"))
        self.assertFalse(self.check("gsc_inspector:analytics", "تم تنفيذ الطلب."))

    def test_blogger_audit_requires_audit_report_header_and_count(self):
        report = "تقرير تدقيق Blogger للقراءة فقط\nعدد المقالات التي جرى جلبها وتحليل محتواها: 90"
        self.assertTrue(self.check("blogger_audit:all_live_posts_read_only", report))
        self.assertFalse(self.check("blogger_audit:all_live_posts_read_only", "تم الفحص."))

    def test_errors_and_unknown_tools_never_pass(self):
        self.assertFalse(self.check("live_search_bot", "تعذر جلب النتائج https://example.com"))
        self.assertFalse(self.check("unknown_tool", "تم بنجاح."))


if __name__ == "__main__":
    unittest.main()
