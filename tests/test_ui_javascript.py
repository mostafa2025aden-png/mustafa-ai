import ast
import pathlib
import re
import shutil
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class UIJavaScriptSyntaxTests(unittest.TestCase):
    def test_inline_scripts_parse_with_node(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed on this runner")
        module = ast.parse((ROOT / "ui.py").read_text(encoding="utf-8"))
        html = None
        for statement in module.body:
            if isinstance(statement, ast.Assign):
                if any(isinstance(target, ast.Name) and target.id == "HTML_UI" for target in statement.targets):
                    html = ast.literal_eval(statement.value)
                    break
        self.assertIsNotNone(html, "HTML_UI assignment not found")
        scripts = re.findall(r"<script\\b[^>]*>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
        self.assertTrue(scripts, "No inline JavaScript found")
        for index, script in enumerate(scripts, start=1):
            result = subprocess.run([node, "--check"], input=script, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, f"Inline script {index} has syntax errors:\\n{result.stderr}")


if __name__ == "__main__":
    unittest.main()
