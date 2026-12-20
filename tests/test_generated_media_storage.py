import unittest
from unittest.mock import Mock, call, patch

from tools import _upload_image_to_github


class GeneratedMediaStorageTests(unittest.TestCase):
    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("tools.requests.put")
    @patch("tools.requests.get")
    def test_existing_asset_branch_is_used_for_upload(self, mock_get, mock_put):
        mock_get.return_value = Mock(status_code=200)
        mock_put.return_value = Mock(status_code=201)

        result = _upload_image_to_github(b"image-bytes", "img_unique.jpg")

        self.assertIn("@media-generated-assets/images/img_unique.jpg", result)
        self.assertEqual(mock_put.call_count, 1)
        payload = mock_put.call_args.kwargs["json"]
        self.assertEqual(payload["branch"], "media-generated-assets")
        self.assertNotIn("main", payload["branch"])

    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("tools.requests.put")
    @patch("tools.requests.post")
    @patch("tools.requests.get")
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

        result = _upload_image_to_github(b"image-bytes", "img_unique.jpg")

        self.assertTrue(result.startswith("https://cdn.jsdelivr.net/"))
        self.assertEqual(mock_post.call_args.kwargs["json"]["ref"], "refs/heads/media-generated-assets")
        self.assertEqual(mock_put.call_args.kwargs["json"]["branch"], "media-generated-assets")

    @patch.dict(
        "os.environ",
        {"GITHUB_TOKEN": "test-token", "MUSTAFA_AI_ASSET_BRANCH": "main"},
        clear=False,
    )
    @patch("tools.requests.get")
    def test_main_branch_is_never_used_for_generated_assets(self, mock_get):
        result = _upload_image_to_github(b"image-bytes", "img_unique.jpg")
        self.assertEqual(result, "")
        mock_get.assert_not_called()

    @patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}, clear=False)
    @patch("tools.requests.get")
    def test_invalid_filename_is_rejected(self, mock_get):
        result = _upload_image_to_github(b"image-bytes", "../unsafe.jpg")
        self.assertEqual(result, "")
        mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
