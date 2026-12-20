import os
import unittest
from unittest.mock import patch

import agent_adk


class GeminiQuotaRetryPolicyTests(unittest.TestCase):
    @patch.dict(os.environ, {"GOOGLE_API_KEY": "original-key"}, clear=True)
    def test_quota_stops_key_rotation_for_same_model(self):
        attempts = []

        def fake_run_once(message, model, mems="", hist="", user="مصطفى"):
            attempts.append((model, os.environ.get("GOOGLE_API_KEY")))
            if len(attempts) == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")
            return "تم الرد", {}

        with patch("agent_adk.get_gemini_api_keys", return_value=["key-one", "key-two"]), patch(
            "agent_adk._run_once", side_effect=fake_run_once
        ):
            result = agent_adk.run_adk_chat("مرحبا")

        self.assertEqual(result["reply"], "تم الرد")
        self.assertEqual(
            attempts,
            [
                (agent_adk.MODELS[0], "key-one"),
                (agent_adk.MODELS[1], "key-one"),
            ],
        )
        self.assertEqual(os.environ.get("GOOGLE_API_KEY"), "original-key")

    @patch.dict(os.environ, {"GOOGLE_API_KEY": "original-key"}, clear=True)
    def test_model_quota_cooldown_prevents_repeated_exhausted_requests(self):
        attempts = []
        agent_adk._MODEL_QUOTA_COOLDOWNS.clear()

        def fake_run_once(message, model, mems="", hist="", user="مصطفى"):
            attempts.append(model)
            if model == agent_adk.MODELS[0]:
                raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")
            return "تم الرد", {}

        with patch("agent_adk.get_gemini_api_keys", return_value=["key-one"]), patch(
            "agent_adk._run_once", side_effect=fake_run_once
        ):
            first = agent_adk.run_adk_chat("الأول")
            second = agent_adk.run_adk_chat("الثاني")

        self.assertEqual(first["reply"], "تم الرد")
        self.assertEqual(second["reply"], "تم الرد")
        self.assertEqual(attempts.count(agent_adk.MODELS[0]), 1)
        self.assertEqual(attempts.count(agent_adk.MODELS[1]), 2)
        agent_adk._MODEL_QUOTA_COOLDOWNS.clear()


    @patch.dict(os.environ, {"GOOGLE_API_KEY": "original-key"}, clear=True)
    def test_non_quota_error_still_rotates_credentials(self):
        attempts = []

        def fake_run_once(message, model, mems="", hist="", user="مصطفى"):
            attempts.append((model, os.environ.get("GOOGLE_API_KEY")))
            if len(attempts) == 1:
                raise RuntimeError("401 invalid API key")
            return "نجح المفتاح الاحتياطي", {}

        with patch("agent_adk.get_gemini_api_keys", return_value=["key-one", "key-two"]), patch(
            "agent_adk._run_once", side_effect=fake_run_once
        ):
            result = agent_adk.run_adk_chat("مرحبا")

        self.assertEqual(result["reply"], "نجح المفتاح الاحتياطي")
        self.assertEqual(
            attempts,
            [
                (agent_adk.MODELS[0], "key-one"),
                (agent_adk.MODELS[0], "key-two"),
            ],
        )
        self.assertEqual(os.environ.get("GOOGLE_API_KEY"), "original-key")


if __name__ == "__main__":
    unittest.main()
