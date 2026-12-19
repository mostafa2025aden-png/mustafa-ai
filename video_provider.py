"""Opt-in Cloudflare Workers AI video generation using xAI Grok Imagine Video."""
import math
from urllib.parse import urlsplit

import requests


MODEL = "xai/grok-imagine-video"
API_ROOT = "https://api.cloudflare.com/client/v4/accounts"


def generate_cloudflare_video(script, prompt, account_id, api_token, resolution="720p"):
    account_id = str(account_id or "").strip()
    api_token = str(api_token or "").strip()
    script = str(script or "").strip()
    prompt = str(prompt or "").strip()
    if not account_id or not api_token:
        raise ValueError("Cloudflare account credentials are required.")
    if not prompt:
        raise ValueError("A visual prompt is required.")

    resolution = resolution if resolution in {"480p", "720p"} else "720p"
    spoken_words = len(script.split())
    duration = max(5, min(15, math.ceil(spoken_words / 2.4))) if spoken_words else 5
    narration = (
        "\n\nInclude natural, clearly spoken Arabic narration and synchronized audio. "
        "Use this narration verbatim; do not translate or invent extra spoken words:\n"
        + script[:1800]
    ) if script else "\n\nUse natural synchronized ambient audio and sound effects."

    payload = {
        "model": MODEL,
        "input": {
            "prompt": (prompt[:1400] + narration)[:3000],
            "aspect_ratio": "16:9",
            "duration": duration,
            "resolution": resolution,
        },
    }
    response = requests.post(
        f"{API_ROOT}/{account_id}/ai/run",
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=240,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Cloudflare video provider returned HTTP {response.status_code}.")

    try:
        data = response.json()
    except ValueError as exc:
        raise RuntimeError("Cloudflare video provider returned invalid JSON.") from exc
    result = data.get("result") or {}
    state = str(data.get("state") or "Completed").lower()
    video_url = result.get("video") if isinstance(result, dict) else ""
    parsed = urlsplit(str(video_url or ""))
    if state not in {"completed", "complete", "success"}:
        raise RuntimeError("Cloudflare video generation did not complete successfully.")
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise RuntimeError("Cloudflare video provider did not return a valid HTTPS video URL.")
    return video_url
