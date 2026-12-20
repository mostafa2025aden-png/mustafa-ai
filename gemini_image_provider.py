"""Gemini Developer API image generation with conservative quota-aware fallback."""
import base64
import requests


IMAGE_MODELS = ("gemini-3.1-flash-image", "gemini-2.5-flash-image")
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _extract_image_payload(response_json):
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
            if not mime.startswith("image/") or not isinstance(encoded, str) or not encoded:
                continue
            try:
                raw = base64.b64decode(encoded, validate=True)
            except Exception:
                continue
            if len(raw) >= 1024:
                return raw
    return b""


def generate_gemini_image(prompt, api_keys, post=None):
    """Try supported image models; don't rotate keys after project/model quota exhaustion."""
    post = post or requests.post
    keys = [str(key).strip() for key in (api_keys or []) if str(key).strip()]
    if not keys:
        return b""

    for model in IMAGE_MODELS:
        model_quota_exhausted = False
        for key in keys:
            try:
                response = post(
                    API_URL.format(model=model),
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": key,
                    },
                    json={
                        "contents": [{"parts": [{"text": str(prompt or "")[:6000]}]}],
                        "generationConfig": {
                            "responseModalities": ["TEXT", "IMAGE"],
                            "imageConfig": {"aspectRatio": "16:9", "imageSize": "1K"},
                        },
                    },
                    timeout=75,
                )
            except Exception:
                break

            if response.status_code == 429:
                model_quota_exhausted = True
                break
            if response.status_code in (401, 403):
                continue
            if response.status_code != 200:
                break
            try:
                image_bytes = _extract_image_payload(response.json())
            except Exception:
                image_bytes = b""
            if image_bytes:
                return image_bytes
            break

        if model_quota_exhausted:
            continue
    return b""
