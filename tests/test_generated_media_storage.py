import ast
import base64
import os
import pathlib
import re
import unittest
import urllib.parse
import requests
from unittest.mock import Mock, patch


ROOT = pathlib.Path(__file__).resolve().parents[1]


class GeneratedMediaStorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / "tools.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_upload_image_to_github"
        )
        isolated = ast.Module(body=[function], type_ignores=[])
        namespace = {
            "os": os,
            "re": re,
            "urllib": urllib,
            "requests": requests,
            "base64": base64,
        }
        exec(compile(ast.fix_missing_locations(isolated), "tools.py", "exec"), namespace)
        cls.upload = staticmethod(namespace["_upload_image_to_github"])

    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("requests.put")
    @patch("requests.get")
    def test_existing_asset_branch_is_used_for_upload(self, mock_get, mock_put):
        mock_get.return_value = Mock(status_code=200)
        mock_put.return_value = Mock(status_code=201)

        result = self.upload(b"image-bytes", "img_unique.jpg")

        self.assertIn("@media-generated-assets/images/img_unique.jpg", result)
        self.assertEqual(mock_put.call_count, 1)
        payload = mock_put.call_args.kwargs["json"]
        self.assertEqual(payload["branch"], "media-generated-assets")
        self.assertNotEqual(payload["branch"], "main")

    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("requests.put")
    @patch("requests.post")
    @patch("requests.get")
    def test_missing_asset_branch_is_created_from_main_then_used(
        self, mock_get, mock_post, mock_put
    ):
        mock_get.side_effect = [
            Mock(status_code=404),
            Mock(status_code=200, json=lambda: {"commit": {"sha": "main-sha"}}),
            Mock(status_code=200),
        ]
        mock_post.return_value = Mock(status_code=201)
        mock_put.return_value = Mock(status_code=201)

        result = self.upload(b"image-bytes", "img_unique.jpg")

        self.assertTrue(result.startswith("https://cdn.jsdelivr.net/"))
        self.assertEqual(mock_post.call_args.kwargs["json"]["ref"], "refs/heads/media-generated-assets")
        self.assertEqual(mock_put.call_args.kwargs["json"]["branch"], "media-generated-assets")

    @patch.dict(
        "os.environ",
        {"GITHUB_TOKEN": "test-token", "MUSTAFA_AI_ASSET_BRANCH": "main"},
        clear=False,
    )
    @patch("requests.get")
    def test_main_branch_is_never_used_for_generated_assets(self, mock_get):
        result = self.upload(b"image-bytes", "img_unique.jpg")
        self.assertEqual(result, "")
        mock_get.assert_not_called()

    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("requests.get")
    def test_invalid_filename_is_rejected(self, mock_get):
        result = self.upload(b"image-bytes", "../unsafe.jpg")
        self.assertEqual(result, "")
        mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
