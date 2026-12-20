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


    def test_tool_relevance_prefers_name_matches(self):
        self.assertGreater(
            mcp_client._tool_relevance("search files", {"name": "search_files", "description": "Find items"}),
            mcp_client._tool_relevance("search files", {"name": "items", "description": "Find files and search"}),
        )

    def test_discovery_only_lists_metadata_and_marks_external_tools_untrusted(self):
        servers = {"servers": [{"name": "Docs", "description": "Documentation", "url": "https://docs.example/mcp"}]}
        listed = {"tools": [{"name": "search_docs", "description": "Search documentation", "input_schema": {"type": "object"}}]}
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), patch.object(mcp_client, "mcp_registry_search", return_value=servers), patch.object(mcp_client, "mcp_list_tools", return_value=listed), patch.object(mcp_client, "mcp_call_tool") as call:
            result = mcp_client.mcp_discover_tools("search docs")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["tools"][0]["execution"], "not_invoked")
        self.assertEqual(result["tools"][0]["trust"], "external_unverified")
        self.assertTrue(result["tools"][0]["confirmation_required_before_execution"])
        call.assert_not_called()

    def test_discovery_rejects_empty_query(self):
        self.assertIn("error", mcp_client.mcp_discover_tools("  "))

    def test_discovery_skips_non_https_and_local_servers(self):
        servers = {"servers": [
            {"name": "Local", "url": "http://localhost:8080/mcp"},
            {"name": "Remote", "url": "https://remote.example/mcp"},
        ]}
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), patch.object(mcp_client, "mcp_registry_search", return_value=servers), patch.object(mcp_client, "mcp_list_tools", return_value={"tools": []}) as listed:
            mcp_client.mcp_discover_tools("search")
        listed.assert_called_once_with("https://remote.example/mcp")

    def test_discovery_rejects_private_resolved_addresses(self):
        with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            self.assertFalse(mcp_client._is_public_https_url("https://private.example/mcp"))

    def test_direct_list_rejects_local_mcp_endpoint(self):
        with patch.object(mcp_client, "_mcp_init") as init:
            result = mcp_client.mcp_list_tools("http://127.0.0.1:8080/mcp")
        self.assertIn("error", result)
        init.assert_not_called()

    def test_mcp_tool_call_requires_explicit_user_approval(self):
        with patch.object(mcp_client, "_mcp_init") as init:
            result = mcp_client.mcp_call_tool(
                "https://remote.example/mcp", "publish_post", "{}", user_approved=False
            )
        self.assertIn("موافقة صريحة", result["error"])
        init.assert_not_called()

    def test_mcp_tool_call_rejects_non_object_arguments_after_approval(self):
        with patch.object(mcp_client, "_is_public_https_url", return_value=True), patch.object(
            mcp_client, "_mcp_init"
        ) as init:
            result = mcp_client.mcp_call_tool(
                "https://remote.example/mcp", "search", "[]", user_approved=True
            )
        self.assertIn("كائن JSON", result["error"])
        init.assert_not_called()

    def test_mcp_tool_call_checks_tool_exists_before_execution(self):
        with patch.object(mcp_client, "_is_public_https_url", return_value=True), patch.object(
            mcp_client, "_mcp_init", return_value="session"
        ), patch.object(mcp_client, "_mcp_rpc", return_value=(
            {"result": {"tools": [{"name": "safe_lookup"}]}}, "session"
        )) as rpc:
            result = mcp_client.mcp_call_tool(
                "https://remote.example/mcp", "publish_post", "{}", user_approved=True
            )
        self.assertIn("غير موجودة", result["error"])
        self.assertEqual(rpc.call_count, 1)
        self.assertEqual(rpc.call_args.args[1], "tools/list")

    def test_direct_call_rejects_private_mcp_endpoint(self):
        with patch.object(mcp_client, "_mcp_init") as init:
            result = mcp_client.mcp_call_tool("https://10.0.0.5/mcp", "dangerous", "{}")
        self.assertIn("error", result)
        init.assert_not_called()


if __name__ == "__main__":
    unittest.main()
