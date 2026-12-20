import ast
import io
import os
import pathlib
import sys
import types
import unittest
import warnings
from unittest.mock import patch


ROOT = pathlib.Path(__file__).resolve().parents[1]


class FakeImage:
    def __init__(self, fmt="JPEG", size=(640, 480), mode="RGB", fail_verify=False):
        self.format = fmt
        self.size = size
        self.mode = mode
        self.info = {}
        self.fail_verify = fail_verify

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def verify(self):
        if self.fail_verify:
            raise ValueError("bad image")

    def thumbnail(self, size):
        self.size = (min(self.size[0], size[0]), min(self.size[1], size[1]))

    def convert(self, mode):
        self.mode = mode
        return self

    def save(self, output, format, **kwargs):
        output.write(b"normalized-image-bytes")


class FakeUpload:
    def __init__(self, data):
        self.data = data

    def read(self, size=-1):
        return self.data[:size]


class UploadedImageValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_process_uploaded_image"
        )
        isolated = ast.Module(body=[function], type_ignores=[])
        namespace = {"os": os, "warnings": warnings}
        exec(compile(ast.fix_missing_locations(isolated), "app.py", "exec"), namespace)
        cls.process = staticmethod(namespace["_process_uploaded_image"])

    def _pil_modules(self, image):
        fake_image_module = types.SimpleNamespace(
            open=lambda stream: image,
            DecompressionBombWarning=type("DecompressionBombWarning", (Warning,), {}),
        )
        fake_image_ops = types.SimpleNamespace(exif_transpose=lambda value: value)
        fake_pil = types.ModuleType("PIL")
        fake_pil.Image = fake_image_module
        fake_pil.ImageOps = fake_image_ops
        return {"PIL": fake_pil}

    def test_valid_jpeg_is_reencoded_with_server_selected_mime(self):
        with patch.dict(sys.modules, self._pil_modules(FakeImage())):
            data, mime, ext, error = self.process(FakeUpload(b"source-image"))
        self.assertEqual(data, b"normalized-image-bytes")
        self.assertEqual((mime, ext, error), ("image/jpeg", ".jpg", ""))

    def test_rejects_unsupported_formats_and_huge_dimensions(self):
        with patch.dict(sys.modules, self._pil_modules(FakeImage(fmt="GIF"))):
            self.assertTrue(self.process(FakeUpload(b"image"))[3])
        with patch.dict(sys.modules, self._pil_modules(FakeImage(size=(10000, 10000)))):
            self.assertTrue(self.process(FakeUpload(b"image"))[3])

    def test_rejects_corrupt_image_data(self):
        with patch.dict(sys.modules, self._pil_modules(FakeImage(fail_verify=True))):
            self.assertTrue(self.process(FakeUpload(b"image"))[3])

    def test_enforces_upload_byte_limit(self):
        with patch.dict(os.environ, {"MAX_UPLOAD_BYTES": "4"}), patch.dict(
            sys.modules, self._pil_modules(FakeImage())
        ):
            result = self.process(FakeUpload(b"12345"))
        self.assertIn("يتجاوز", result[3])


if __name__ == "__main__":
    unittest.main()
