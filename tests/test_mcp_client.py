import unittest
from unittest.mock import Mock, patch

import mcp_client


class MCPResponseParsingTests(unittest.TestCase):
    def test_parses_regular_json_response(self):
        response = Mock()
        response.headers = {"Content-Type": "application/json"}
        response.text = '{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'
        response.json.return_value = {"jsonrpc": "2.0", "id": 1, "result": {"ok": True}}

        self.assertEqual(mcp_client._parse_mcp_response(response)["result"], {"ok": True})

    def test_parses_sse_json_response(self):
        response = Mock()
        response.headers = {"Content-Type": "text/event-stream"}
        response.text = 'event: message\ndata: {"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n\n'

        self.assertEqual(mcp_client._parse_mcp_response(response)["result"], {"ok": True})

    def test_rejects_invalid_json_response(self):
        response = Mock()
        response.headers = {"Content-Type": "application/json"}
        response.text = "not-json"
        response.json.side_effect = ValueError("invalid json")

        with self.assertRaisesRegex(RuntimeError, "invalid JSON"):
            mcp_client._parse_mcp_response(response)

    def test_rejects_non_object_rpc_response(self):
        response = Mock()
        response.status_code = 200
        response.headers = {}
        response.text = "[1,2,3]"
        response.json.return_value = [1, 2, 3]

        with patch.object(mcp_client.requests, "post", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "unexpected response type"):
                mcp_client._mcp_rpc("https://example.test/mcp", "tools/list")


if __name__ == "__main__":
    unittest.main()
