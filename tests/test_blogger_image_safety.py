import ast
import pathlib
import re
import html
import base64
import io
import urllib.parse
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class _FakeImage:
    def __init__(self, raw):
        self.raw = raw
        self.format = "PNG" if raw.startswith(bytes([137, 80, 78, 71, 13, 10, 26, 10])) else "UNKNOWN"

    def verify(self):
        if self.format == "UNKNOWN":
            raise ValueError("invalid image")


class _FakeImageFactory:
    @staticmethod
    def open(stream):
        return _FakeImage(stream.read())


class BloggerImageSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "tools.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_build_blogger_image_html"
        )
        isolated = ast.Module(body=[function], type_ignores=[])
        namespace = {"re": re, "html": html, "urllib": urllib, "base64": base64, "io": io, "Image": _FakeImageFactory}
        exec(compile(ast.fix_missing_locations(isolated), "tools.py", "exec"), namespace)
        cls.build = staticmethod(namespace["_build_blogger_image_html"])

    def test_accepts_https_image_and_escapes_attributes(self):
        block, error = self.build("https://cdn.example.com/a.jpg?x=1&y=2", 'مصطفى" onerror="alert(1)')
        self.assertIsNone(error)
        self.assertIn("https://cdn.example.com/a.jpg?x=1&amp;y=2", block)
        self.assertIn("مصطفى&quot; onerror=&quot;alert(1)", block)
        self.assertNotIn('alt="مصطفى" onerror=', block)

    def test_rejects_script_and_non_https_schemes(self):
        for url in ("javascript:alert(1)", "http://example.com/a.jpg", "file:///etc/passwd", "https://example.com\\\\evil.jpg"):
            block, error = self.build(url, "صورة")
            self.assertEqual(block, "")
            self.assertIsNotNone(error)

    def test_rejects_embedded_html_and_invalid_data_uri(self):
        for url in ('https://example.com/x" onerror="alert(1)', "data:text/html;base64,PHNjcmlwdD4="):
            block, error = self.build(url, "صورة")
            self.assertEqual(block, "")
            self.assertIsNotNone(error)

    def test_accepts_valid_image_data_uri(self):
        block, error = self.build("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg==", "صورة")
        self.assertIsNone(error)
        self.assertIn("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg==", block)


if __name__ == "__main__":
    unittest.main()
