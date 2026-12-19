import unittest

from python_tool import run_python


class PythonToolSafetyTests(unittest.TestCase):
    def test_basic_calculation_runs(self):
        self.assertEqual(run_python("x = 7 * 6\nprint(x)"), "42")

    def test_simple_bounded_loop_runs(self):
        self.assertEqual(run_python("total = 0\nfor n in range(4):\n    total = total + n\nprint(total)"), "6")

    def test_imports_are_rejected(self):
        result = run_python("import os\nprint('bad')")
        self.assertIn("غير مسموح", result)

    def test_attribute_access_is_rejected(self):
        result = run_python("print((1).__class__)")
        self.assertIn("غير مسموح", result)

    def test_file_and_network_calls_are_rejected(self):
        result = run_python("open('/tmp/x', 'w')")
        self.assertIn("يسمح فقط", result)

    def test_large_loop_is_rejected(self):
        result = run_python("for n in range(999999):\n    print(n)")
        self.assertIn("5000", result)


if __name__ == "__main__":
    unittest.main()
