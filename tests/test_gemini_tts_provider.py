import base64
import struct
import unittest
from unittest.mock import Mock

from gemini_tts_provider import generate_gemini_tts


def make_wav():
    samples = b"\\x00\\x00" * 8
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + len(samples), b"WAVE", b"fmt ", 16,
        1, 1, 24000, 48000, 2, 16, b"data", len(samples),
    )
    return header + samples


class GeminiTTSProviderTests(unittest.TestCase):
    def _response(self, status, audio=None, mime="audio/wav"):
        response = Mock()
        response.status_code = status
        if audio is None:
            response.json.return_value = {}
        else:
            response.json.return_value = {
                "candidates": [{
                    "content": {"parts": [{
                        "inlineData": {
                            "mimeType": mime,
                            "data": base64.b64encode(audio).decode("ascii"),
                        }
                    }]}
                }]
            }
        return response

    def test_calls_generate_content_with_audio_modality_and_returns_wav(self):
        expected = make_wav()
        post = Mock(return_value=self._response(200, expected))
        result = generate_gemini_tts("مرحبا بك", ["key-a"], post=post)
        self.assertEqual(result, expected)
        args, kwargs = post.call_args
        self.assertIn("gemini-3.8-flash-lite-tts:generateContent", args[0])
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], "key-a")
        self.assertEqual(kwargs["json"]["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(kwargs["json"]["generationConfig"]["speechConfig"]["voiceConfig"]["voice"], "Kore")

    def test_rotates_keys_after_authentication_failure(self):
        expected = make_wav()
        post = Mock(side_effect=[self._response(401), self._response(200, expected)])
        self.assertEqual(generate_gemini_tts("مرحبا", ["bad", "good"], post=post), expected)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "good")

    def test_does_not_rotate_keys_after_quota_exhaustion(self):
        post = Mock(return_value=self._response(429))
        self.assertEqual(generate_gemini_tts("مرحبا", ["key-a", "key-b"], post=post), b"")
        self.assertEqual(post.call_count, 1)

    def test_rejects_non_wav_or_malformed_audio_payload(self):
        text_audio = self._response(200, b"not a wave" * 20, mime="audio/mpeg")
        post = Mock(return_value=text_audio)
        self.assertEqual(generate_gemini_tts("مرحبا", ["key-a"], post=post), b"")

    def test_no_keys_does_not_call_provider(self):
        post = Mock()
        self.assertEqual(generate_gemini_tts("مرحبا", [], post=post), b"")
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
