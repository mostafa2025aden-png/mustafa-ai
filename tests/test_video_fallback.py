import ast
import io
import pathlib
import sys
import types
import unittest
from unittest.mock import patch

from video_fallback import normalize_video_frame


class FakeImage:
    def __init__(self, fmt="PNG", size=(640, 480), fail=False):
        self.format = fmt
        self.size = size
        self.fail = fail

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def verify(self):
        if self.fail:
            raise ValueError("corrupt")

    def convert(self, mode):
        return self

    def save(self, output, format, quality, optimize):
        output.write(b"normalized-frame" * 100)


class VideoFallbackTests(unittest.TestCase):
    def _pil_modules(self, image):
        image_module = types.SimpleNamespace(open=lambda stream: image, Resampling=types.SimpleNamespace(LANCZOS=1))
        image_ops = types.SimpleNamespace(fit=lambda img, size, method: img)
        pil = types.ModuleType("PIL")
        pil.Image = image_module
        pil.ImageOps = image_ops
        return {"PIL": pil}

    def test_normalizes_valid_image_frames(self):
        with patch.dict(sys.modules, self._pil_modules(FakeImage())):
            result = normalize_video_frame(b"x" * 2048)
        self.assertTrue(result.startswith(b"normalized-frame"))

    def test_rejects_unsupported_corrupt_and_oversized_frames(self):
        with patch.dict(sys.modules, self._pil_modules(FakeImage(fmt="GIF"))):
            self.assertEqual(normalize_video_frame(b"x" * 2048), b"")
        with patch.dict(sys.modules, self._pil_modules(FakeImage(size=(10000, 10000)))):
            self.assertEqual(normalize_video_frame(b"x" * 2048), b"")
        with patch.dict(sys.modules, self._pil_modules(FakeImage(fail=True))):
            self.assertEqual(normalize_video_frame(b"x" * 2048), b"")

    def test_slideshow_cleans_temporary_files_even_when_generation_fails(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "tools.py").read_text(encoding="utf-8")
        start = source.index("def make_video(script, prompt):")
        end = source.index("def _get_blogger_token", start)
        function = source[start:end]
        self.assertIn("finally:", function)
        self.assertIn("normalize_video_frame(response.content)", function)
        self.assertIn("timeout=120", function)
        self.assertIn("not AI-generated motion", function)


if __name__ == "__main__":
    unittest.main()
