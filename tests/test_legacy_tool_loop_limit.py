import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class LegacyToolLoopLimitTests(unittest.TestCase):
    def test_legacy_loop_reports_limit_instead_of_claiming_success(self):
        source = (ROOT / "app.py").read_text(encoding="utf-8")
        run_agent = source.split("def run_agent(", 1)[1].split("\n\ndef background_worker", 1)[0]
        self.assertIn("for step in range(8):", run_agent)
        self.assertIn('media["tool_loop_limit_reached"] = True', run_agent)
        self.assertIn("لم يتم تأكيد اكتمال المهمة", run_agent)
        self.assertNotIn('return "تم التنفيذ بنجاح ✅", media', run_agent)


if __name__ == "__main__":
    unittest.main()
