import unittest

from article_sanitizer import sanitize_article_html, safe_article_url, safe_json_script_dumps
import json


class ArticleSanitizerTests(unittest.TestCase):
    def test_removes_script_iframe_and_event_handlers(self):
        raw = '<h2 onclick="alert(1)">عنوان</h2><script>alert(1)</script><iframe src="https://evil.test"></iframe><img src="https://cdn.example/a.jpg" onerror="alert(1)">'
        clean = sanitize_article_html(raw)
        self.assertIn("<h2>عنوان</h2>", clean)
        self.assertNotIn("<script", clean)
        self.assertNotIn("alert(1)", clean)
        self.assertNotIn("<iframe", clean)
        self.assertNotIn("onerror", clean)

    def test_rejects_javascript_links_and_non_https_images(self):
        clean = sanitize_article_html('<a href="javascript:alert(1)">رابط</a><img src="http://example.com/a.jpg">')
        self.assertIn("<a>رابط</a>", clean)
        self.assertNotIn("javascript:", clean)
        self.assertNotIn("http://example.com", clean)

    def test_preserves_safe_arabic_formatting_and_styles(self):
        raw = '<div dir="rtl" style="background:#0f172a;color:#fff;padding:18px;position:fixed"><h2>العنوان</h2><p>نص المقال</p><strong>مهم</strong></div>'
        clean = sanitize_article_html(raw)
        self.assertIn('dir="rtl"', clean)
        self.assertIn("background:#0f172a;color:#fff;padding:18px", clean)
        self.assertNotIn("position:fixed", clean)
        self.assertIn("<strong>مهم</strong>", clean)


    def test_json_ld_values_cannot_close_script_element(self):
        payload = {"headline": '</script><script>alert(1)</script>&'}
        encoded = safe_json_script_dumps(payload)
        self.assertNotIn("</script>", encoded.lower())
        self.assertNotIn("<script", encoded.lower())
        self.assertEqual(json.loads(encoded), payload)

    def test_json_ld_image_requires_https(self):
        self.assertEqual(safe_article_url("https://cdn.example.com/image.png", image=True), "https://cdn.example.com/image.png")
        self.assertEqual(safe_article_url("http://example.com/image.png", image=True), "")
        self.assertEqual(safe_article_url("javascript:alert(1)", image=True), "")

    def test_adds_safe_rel_for_new_window_links(self):
        clean = sanitize_article_html('<a href="https://example.com" target="_blank">مصدر</a>')
        self.assertIn('rel="noopener noreferrer"', clean)


if __name__ == "__main__":
    unittest.main()
