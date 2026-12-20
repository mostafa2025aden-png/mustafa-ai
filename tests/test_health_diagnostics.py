import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class HealthDiagnosticsRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (ROOT / "app.py").read_text(encoding="utf-8")
        cls.ui = (ROOT / "ui.py").read_text(encoding="utf-8")

    def test_diagnostics_are_owner_only(self):
        route = self.app.split('def health():', 1)[1].split('\n\n@app.route', 1)[0]
        self.assertIn('if session.get("is_owner"):', route)
        self.assertIn('"storage": {', route)
        self.assertIn('"gemini_key_count": gemini_key_count', route)

    def test_storage_is_reported_as_persistent_only_on_data_mount(self):
        self.assertIn('data_mount = os.path.realpath("/var/data")', self.app)
        self.assertIn('os.path.commonpath([data_mount, resolved_db_path]) == data_mount', self.app)
        self.assertIn('قاعدة SQLite ليست على قرص دائم', self.app)

    def test_health_report_does_not_expose_secret_values(self):
        route = self.app.split('def health():', 1)[1].split('\n\n@app.route', 1)[0]
        self.assertIn('"secret_key_configured": bool', route)
        self.assertNotIn('os.environ.get("SECRET_KEY")}', route)
        self.assertNotIn('GEMINI_API_KEY" :', route)

    def test_ui_displays_storage_and_key_readiness(self):
        self.assertIn('d.gemini_key_count??0', self.ui)
        self.assertIn('storage.persistent', self.ui)
        self.assertIn('storage.warning', self.ui)


if __name__ == "__main__":
    unittest.main()
