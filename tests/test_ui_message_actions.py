import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class UIMessageActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = (ROOT / "ui.py").read_text(encoding="utf-8")

    def test_code_blocks_have_copy_action(self):
        self.assertIn("function copyCode(button)", self.ui)
        self.assertIn("class=\"code-copy\"", self.ui)
        self.assertIn("copyCode(this)", self.ui)
        self.assertIn("code-block", self.ui)

    def test_message_copy_excludes_embedded_controls(self):
        self.assertIn("clone.querySelectorAll('.code-copy').forEach(el=>el.remove())", self.ui)


if __name__ == "__main__":
    unittest.main()
