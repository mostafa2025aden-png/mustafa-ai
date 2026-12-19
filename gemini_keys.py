"""Read Gemini API credentials from environment without exposing their values."""
import os


def get_gemini_api_keys():
    """Return configured Gemini keys in priority order, de-duplicated."""
    names = ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
    keys = []
    seen = set()
    for name in names:
        value = (os.environ.get(name) or "").strip()
        if value and value not in seen:
            keys.append(value)
            seen.add(value)
    return keys
