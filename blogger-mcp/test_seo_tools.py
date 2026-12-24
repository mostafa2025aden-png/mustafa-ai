import unittest

from seo_tools import inspect_theme_xml, suggest_description, visible_text


class SeoToolsTests(unittest.TestCase):
    def test_html_is_stripped_and_hidden_text_ignored(self):
        self.assertEqual(visible_text("<p>Hello &amp; welcome</p><script>bad()</script>"), "Hello & welcome")

    def test_description_is_bounded(self):
        value = suggest_description("عنوان", "<p>" + ("شرح عملي للمشكلة وطريقة حلها. " * 20) + "</p>")
        self.assertLessEqual(len(value), 156)
        self.assertGreaterEqual(len(value), 70)

    def test_invalid_length_rejected(self):
        with self.assertRaises(ValueError):
            suggest_description("title", "some content", 200)

    def test_theme_xml_detects_dynamic_description_and_zoom(self):
        xml = """<html><head><meta name="description" expr:content="data:view.description"/><meta name="viewport" content="width=device-width, maximum-scale=1"/></head></html>"""
        result = inspect_theme_xml(xml)
        self.assertTrue(result["valid_xml"])
        self.assertTrue(result["dynamic_description_detected"])
        self.assertTrue(result["viewport_blocks_zoom"])

    def test_malformed_xml_reported(self):
        self.assertFalse(inspect_theme_xml("<html><head>")["valid_xml"])


if __name__ == "__main__":
    unittest.main()
