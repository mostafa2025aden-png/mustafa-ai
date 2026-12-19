import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class SecurityGuardRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (ROOT / "app.py").read_text(encoding="utf-8")
        cls.config = (ROOT / "config.py").read_text(encoding="utf-8")
        cls.tools = (ROOT / "tools.py").read_text(encoding="utf-8")

    def test_no_built_in_owner_password_fallback(self):
        self.assertIn('OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "").strip()', self.app)
        self.assertIn('OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "")', self.config)
        self.assertNotIn('Mustafa2026@', self.app + self.config)

    def test_google_bridge_has_no_built_in_shared_secret(self):
        self.assertNotIn('mustafa_bridge_2026_x9k', self.tools)
        self.assertIn('GOOGLE_BRIDGE_SECRET', self.tools)
        self.assertIn('if not secret:', self.tools)

    def test_cron_routes_do_not_trust_referer(self):
        self.assertNotIn('request.headers.get("Referer"', self.app)
        self.assertIn('request.headers.get("X-Cron-Secret")', self.app)
        self.assertIn('secrets.compare_digest(supplied, configured)', self.app)

    def test_login_has_rate_limit_and_constant_time_compare(self):
        self.assertIn('_LOGIN_MAX_ATTEMPTS = 5', self.app)
        self.assertIn('def _login_is_limited(ip):', self.app)
        self.assertIn('secrets.compare_digest(pwd, OWNER_PASSWORD)', self.app)

    def test_diagnostic_routes_require_owner_session(self):
        for route in ("adk_mcp_check", "adk_agent_check", "mcp_tools_check", "adk_chat_check"):
            marker = f"def {route}():"
            self.assertIn(marker, self.app)
            body = self.app.split(marker, 1)[1].split("\n\n@app.route", 1)[0]
            self.assertIn('if not session.get("is_owner"):', body)

    def test_ai_self_edit_is_forced_to_a_feature_branch_and_pr(self):
        self.assertIn('or "mustafa-ai/self-upgrade"', self.app)
        self.assertIn('branch.lower() in {"main", "master"}', self.app)
        self.assertIn('"branch": branch', self.app)
        self.assertIn('"head": f"mostafa2025aden-png:{branch}"', self.app)
        self.assertIn('f"{repo_url}/pulls"', self.app)

    def test_background_tasks_persist_failure_and_expose_status(self):
        self.assertIn('def background_worker(job_id, full_msg, u, mems, hist, b64, mime):', self.app)
        worker = self.app.split('def background_worker(', 1)[1].split('def background_autopost_task', 1)[0]
        self.assertIn('except Exception as exc:', worker)
        self.assertIn('❌ فشل تنفيذ المهمة:', worker)
        self.assertIn('@app.route("/task_status/<int:job_id>"', self.app)
        self.assertIn('"status": task["status"]', self.app)

    def test_ui_polls_background_tasks_without_forced_reload(self):
        ui = (ROOT / "ui.py").read_text(encoding="utf-8")
        self.assertIn('function pollBackgroundTask(jobId, bubble, attempts=0)', ui)
        self.assertIn("fetch('/task_status/'+encodeURIComponent(jobId)", ui)
        self.assertNotIn("setTimeout(()=>location.reload(),35000)", ui)

    def test_session_cookie_flags_are_hardened(self):
        self.assertIn("SESSION_COOKIE_HTTPONLY=True", self.app)
        self.assertIn('SESSION_COOKIE_SAMESITE="Lax"', self.app)
        self.assertIn("SESSION_COOKIE_SECURE=", self.app)


if __name__ == "__main__":
    unittest.main()
