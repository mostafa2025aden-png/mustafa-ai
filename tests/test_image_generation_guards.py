import ast
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ImageGenerationGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "tools.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.functions = {
            node.name: node for node in cls.tree.body
            if isinstance(node, ast.FunctionDef)
        }

    def test_provider_bytes_are_validated_before_file_write(self):
        source = ast.get_source_segment(self.source, self.functions["make_image"])
        self.assertIn("_normalize_image_bytes(img_bytes)", source)
        self.assertIn("with open(fp, \"wb\") as f:", source)
        self.assertLess(
            source.index("_normalize_image_bytes(img_bytes)"),
            source.index("with open(fp, \"wb\") as f:"),
        )

    def test_invalid_or_missing_image_does_not_return_unverified_url(self):
        source = ast.get_source_segment(self.source, self.functions["make_image"])
        self.assertIn("if not img_bytes:", source)
        self.assertIn('return ""', source)
        self.assertNotIn("image.pollinations.ai/prompt/", source)

    def test_normalizer_rejects_non_image_payloads(self):
        source = ast.get_source_segment(self.source, self.functions["_normalize_image_bytes"])
        self.assertIn("Image.open(io.BytesIO(img_bytes))", source)
        self.assertIn("except Exception:", source)
        self.assertIn('return b""', source)


if __name__ == "__main__":
    unittest.main()
