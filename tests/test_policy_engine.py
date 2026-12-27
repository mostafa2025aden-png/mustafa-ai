import os
import unittest
import xml.etree.ElementTree as ET

from policy_engine import (
    OWNER, CLIENT_PRO, CLIENT_BASIC, READ, WRITE, PUBLISH, DESTRUCTIVE,
    authorize_tool, classify_tool, required_scope_for_tool, normalize_scopes,
)


class PolicyEngineTests(unittest.TestCase):
    def test_owner_can_use_destructive_tools(self):
        result = authorize_tool("manage_render", {"action": "deploy"}, {"role": OWNER})
        self.assertTrue(result["allowed"])
        self.assertEqual(result["risk"], DESTRUCTIVE)

    def test_client_read_requires_assigned_blog(self):
        identity = {"role": CLIENT_BASIC, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        self.assertTrue(authorize_tool("list_posts", {"blog_id": "101"}, identity)["allowed"])
        self.assertFalse(authorize_tool("list_posts", {"blog_id": "202"}, identity)["allowed"])
        self.assertTrue(authorize_tool("list_posts", {}, identity)["allowed"])
        multi_blog = {**identity, "allowed_blog_ids": ["101", "102"]}
        self.assertFalse(authorize_tool("list_posts", {}, multi_blog)["allowed"])

    def test_client_write_is_tenant_scoped(self):
        identity = {"role": CLIENT_BASIC, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        self.assertTrue(authorize_tool("create_draft", {"blog_id": "101"}, identity)["allowed"])
        self.assertFalse(authorize_tool("create_draft", {"blog_id": "202"}, identity)["allowed"])

    def test_basic_client_cannot_publish_without_server_approval(self):
        identity = {"role": CLIENT_BASIC, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        result = authorize_tool("publish_post", {"blog_id": "101"}, identity)
        self.assertFalse(result["allowed"])
        self.assertEqual(result["risk"], PUBLISH)

    def test_pro_client_can_publish_when_plan_flag_is_server_issued(self):
        identity = {"role": CLIENT_PRO, "tenant_id": "tenant-a",
                    "allowed_blog_ids": ["101"], "publish_enabled": True}
        self.assertTrue(authorize_tool("publish_post", {"blog_id": "101"}, identity)["allowed"])

    def test_client_cannot_use_infrastructure_phone_or_delete(self):
        identity = {"role": CLIENT_PRO, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        for name in ("manage_render", "control_phone", "edit_project_file", "delete_post"):
            self.assertFalse(authorize_tool(name, {"blog_id": "101"}, identity)["allowed"])

    def test_legacy_shared_blog_wrapper_is_denied_to_clients(self):
        identity = {"role": CLIENT_PRO, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        self.assertFalse(authorize_tool("manage_blogger", {"action": "list"}, identity)["allowed"])

    def test_unknown_tool_fails_closed(self):
        identity = {"role": CLIENT_BASIC, "tenant_id": "tenant-a", "allowed_blog_ids": ["101"]}
        result = authorize_tool("unclassified_future_tool", {}, identity)
        self.assertFalse(result["allowed"])
        self.assertEqual(result["risk"], DESTRUCTIVE)

    def test_scope_mapping_and_legacy_alias(self):
        self.assertEqual(required_scope_for_tool("create_draft", {"blog_id": "101"}), "blogger:write")
        self.assertEqual(required_scope_for_tool("publish_post", {"blog_id": "101"}), "blogger:publish")
        self.assertEqual(required_scope_for_tool("delete_post", {"blog_id": "101"}), "admin:system")
        self.assertEqual(normalize_scopes("blogger", legacy_owner=True),
                         {"blogger:read", "blogger:write", "blogger:publish", "admin:system"})

    def test_generic_api_mutations_require_admin_scope(self):
        self.assertEqual(classify_tool("api_request", {"method": "GET"}), READ)
        self.assertEqual(classify_tool("api_request", {"method": "POST"}), DESTRUCTIVE)
        self.assertEqual(required_scope_for_tool("api_request", {"method": "POST"}), "admin:system")

    def test_instruction_file_is_well_formed(self):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "agent_instructions.xml")
        root = ET.parse(path).getroot()
        for section in ("identity", "owner_mode", "client_mode", "rules", "workflow", "security", "tool_policy"):
            self.assertIsNotNone(root.find(section))


if __name__ == "__main__":
    unittest.main()
