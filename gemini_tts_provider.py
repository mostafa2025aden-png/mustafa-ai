"""Gemini 3.8 Flash-Lite TTS provider using the Gemini Developer API."""
import base64
import requests


MODEL = "gemini-3.8-flash-lite-tts"
ENDPOINT = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def _extract_wav(response_json):
    candidates = response_json.get("candidates") if isinstance(response_json, dict) else None
    if not isinstance(candidates, list):
        return b""
    for candidate in candidates:
        content = candidate.get("content") if isinstance(candidate, dict) else None
        parts = content.get("parts") if isinstance(content, dict) else None
        if not isinstance(parts, list):
            continue
        for part in parts:
            if not isinstance(part, dict):
                continue
            inline = part.get("inlineData") or part.get("inline_data") or {}
            mime = str(inline.get("mimeType") or inline.get("mime_type") or "").lower()
            encoded = inline.get("data")
            if not mime.startswith("audio/") or not isinstance(encoded, str) or not encoded:
                continue
            try:
                audio = base64.b64decode(encoded, validate=True)
            except Exception:
                continue
            if len(audio) >= 44 and audio[:4] == b"RIFF" and audio[8:12] == b"WAVE":
                return audio
    return b""


def generate_gemini_tts(text, api_keys, post=None):
    """Generate a complete WAV file; stop key rotation on shared project quota errors."""
    post = post or requests.post
    keys = [str(key).strip() for key in (api_keys or []) if str(key).strip()]
    if not keys or not str(text or "").strip():
        return b""
    payload = {
        "contents": [{"parts": [{"text": str(text)[:450]}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"voice": "Kore"}},
        },
    }
    for key in keys:
        try:
            response = post(
                ENDPOINT,
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
                json=payload,
                timeout=60,
            )
        except Exception:
            break
        if response.status_code == 429:
            break
        if response.status_code in (401, 403):
            continue
        if response.status_code != 200:
            break
        try:
            return _extract_wav(response.json())
        except Exception:
            return b""
    return b""
