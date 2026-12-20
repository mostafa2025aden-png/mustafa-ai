import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class BrowserVoiceFlowTests(unittest.TestCase):

    def test_chat_ui_keeps_polling_running_background_tasks(self):
        source = (ROOT / "ui.py").read_text(encoding="utf-8")
        self.assertIn("data.status==='pending'||data.status==='running'", source)
        self.assertIn("pollBackgroundTask(jobId,bubble,attempts+1)", source)

    def test_voice_flow_waits_for_background_chat_results(self):
        source = (ROOT / "ui.py").read_text(encoding="utf-8")
        self.assertIn("async function waitForLiveTask", source)
        self.assertIn("if (data.job_id) data = await waitForLiveTask(data.job_id, roomId);", source)
        self.assertIn("data.status === 'running'", source)

    def test_voice_flow_handles_missing_browser_permissions_and_apis(self):
        source = (ROOT / "ui.py").read_text(encoding="utf-8")
        self.assertIn("window.SpeechRecognition || window.webkitSpeechRecognition", source)
        self.assertIn("event.error === 'not-allowed'", source)
        self.assertIn("هذا المتصفح لا يدعم التعرف على الكلام", source)
        self.assertIn("لا يدعم القراءة الصوتية", source)

    def test_voice_ui_is_labeled_as_browser_based_not_realtime_model_audio(self):
        source = (ROOT / "ui.py").read_text(encoding="utf-8")
        self.assertIn("المحادثة الصوتية عبر المتصفح", source)
        self.assertNotIn("المحادثة الصوتية الحية", source)


if __name__ == "__main__":
    unittest.main()
