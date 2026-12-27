import os
import tempfile
import unittest
from cryptography.fernet import Fernet

import tenant_store
from policy_engine import CLIENT_BASIC, authorize_tool


class TenantIsolationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = {k: os.environ.get(k) for k in
                    ("DATABASE_URL", "TENANT_DB_PATH", "TENANT_TOKEN_ENCRYPTION_KEY")}
        os.environ.pop("DATABASE_URL", None)
        os.environ["TENANT_DB_PATH"] = os.path.join(self.tmp.name, "tenants.sqlite")
        os.environ["TENANT_TOKEN_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
        tenant_store.init_tenant_schema()

    def tearDown(self):
        for key, value in self.old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def _tenant(self, email, blog_id, refresh):
        account = tenant_store.create_account(email, "long-test-password-2026", email.split("@")[0])
        blogs = [{"id": blog_id, "name": "Blog " + blog_id, "url": "https://" + blog_id + ".example/"}]
        tenant_store.save_google_connection(account["tenant_id"], refresh,
                                             ["https://www.googleapis.com/auth/blogger"],
                                             blogs, blog_id, "google-sub-" + blog_id)
        return account

    def test_tenant_a_cannot_resolve_tenant_b_blog(self):
        a = self._tenant("a@example.test", "blog-a", "refresh-a")
        b = self._tenant("b@example.test", "blog-b", "refresh-b")
        ctx_a = tenant_store.tenant_context(a["tenant_id"])
        self.assertEqual(ctx_a["allowed_blog_ids"], ["blog-a"])
        self.assertNotIn("blog-b", ctx_a["allowed_blog_ids"])
        identity = {"role": CLIENT_BASIC, **ctx_a}
        self.assertTrue(authorize_tool("list_posts", {"blog_id": "blog-a"}, identity)["allowed"])
        self.assertFalse(authorize_tool("list_posts", {"blog_id": "blog-b"}, identity)["allowed"])

    def test_refresh_tokens_are_encrypted_and_tenant_scoped(self):
        a = self._tenant("a2@example.test", "blog-a2", "refresh-secret-a")
        b = self._tenant("b2@example.test", "blog-b2", "refresh-secret-b")
        self.assertEqual(tenant_store.get_tenant_refresh_token(a["tenant_id"]), "refresh-secret-a")
        self.assertEqual(tenant_store.get_tenant_refresh_token(b["tenant_id"]), "refresh-secret-b")
        self.assertNotEqual(tenant_store.get_tenant_refresh_token(a["tenant_id"]),
                            tenant_store.get_tenant_refresh_token(b["tenant_id"]))
        # Reconfirming a selected blog must not erase the original Google scopes.
        tenant_store.save_google_connection(a["tenant_id"], "refresh-secret-a", [],
            [{"id": "blog-a2", "name": "Blog blog-a2", "url": "https://blog-a2.example/"}],
            "blog-a2", "google-sub-blog-a2")
        conn = tenant_store._connect()
        try:
            row = tenant_store._execute(conn,
                "SELECT refresh_token_encrypted,scopes FROM oauth_credentials WHERE tenant_id=?",
                (a["tenant_id"],)).fetchone()
            self.assertNotIn("refresh-secret-a", row[0])
            self.assertIn("auth/blogger", row[1])
        finally:
            conn.close()

    def test_client_a_cannot_access_client_b_or_owner_resources(self):
        a = self._tenant("isolated-a@example.test", "isolated-blog-a", "refresh-a")
        b = self._tenant("isolated-b@example.test", "isolated-blog-b", "refresh-b")
        ctx_a = tenant_store.tenant_context(a["tenant_id"])
        identity = {"role": CLIENT_BASIC, **ctx_a}
        self.assertFalse(authorize_tool("list_posts",
            {"blog_id": "isolated-blog-b"}, identity)["allowed"])
        self.assertFalse(authorize_tool("list_posts",
            {"blog_id": "owner-private-blog"}, identity)["allowed"])
        cross_tenant = authorize_tool("list_posts",
            {"blog_id": "isolated-blog-a"}, identity, resource_tenant_id=b["tenant_id"])
        self.assertFalse(cross_tenant["allowed"])
        # OWNER credentials are not stored under any customer tenant.
        with self.assertRaises(PermissionError):
            tenant_store.get_tenant_refresh_token("owner")

    def test_customer_login_resolves_only_the_registered_tenant(self):
        a = tenant_store.create_account("login-a@example.test", "long-test-password-2026", "A")
        b = tenant_store.create_account("login-b@example.test", "another-long-password-2026", "B")
        signed_in = tenant_store.authenticate("login-a@example.test", "long-test-password-2026")
        self.assertEqual(signed_in["tenant_id"], a["tenant_id"])
        self.assertNotEqual(signed_in["tenant_id"], b["tenant_id"])
        self.assertIsNone(tenant_store.authenticate("login-a@example.test", "another-long-password-2026"))

    def test_unknown_or_inactive_tenant_has_no_context(self):
        self.assertIsNone(tenant_store.tenant_context("not-a-real-tenant"))

    def test_missing_encryption_key_fails_closed(self):
        os.environ.pop("TENANT_TOKEN_ENCRYPTION_KEY", None)
        with self.assertRaises(RuntimeError):
            tenant_store.save_google_token("tenant-x", "refresh", ["blogger"])


if __name__ == "__main__":
    unittest.main()
