import os
import unittest
from unittest.mock import patch

from gemini_keys import get_gemini_api_keys


class GeminiKeySelectionTests(unittest.TestCase):
    def test_reads_all_key_slots_in_priority_order(self):
        env = {"GOOGLE_API_KEY":"one","GEMINI_API_KEY":"two","GEMINI_API_KEY_2":"three","GEMINI_API_KEY_3":"four"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(get_gemini_api_keys(), ["one","two","three","four"])

    def test_deduplicates_same_key(self):
        env = {"GEMINI_API_KEY":"same","GEMINI_API_KEY_2":"same","GEMINI_API_KEY_3":"other"}
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(get_gemini_api_keys(), ["same","other"])

    def test_ignores_empty_values(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY":" ","GEMINI_API_KEY_2":""}, clear=True):
            self.assertEqual(get_gemini_api_keys(), [])


if __name__ == "__main__":
    unittest.main()
