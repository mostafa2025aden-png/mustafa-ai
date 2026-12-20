"""Safe, non-invasive credential-presence diagnostics for external integrations."""

import os


def integration_credential_status(env=None):
    """Return credential-presence metadata only; never expose secret values."""
    env = os.environ if env is None else env

    def present(*names):
        return all(bool(str(env.get(name, "") or "").strip()) for name in names)

    def status(required, optional=()):
        if present(*required):
            return "credentials_present"
        if any(bool(str(env.get(name, "") or "").strip()) for name in required):
            return "incomplete"
        if optional and any(bool(str(env.get(name, "") or "").strip()) for name in optional):
            return "incomplete"
        return "not_configured"

    bridge = status(("GOOGLE_BRIDGE_URL", "GOOGLE_BRIDGE_SECRET"))
    return {
        "github": {"status": status(("GITHUB_TOKEN",))},
        "render": {"status": status(("RENDER_API_KEY",))},
        "blogger": {"status": status(("BLOGGER_CLIENT_ID", "BLOGGER_CLIENT_SECRET", "BLOGGER_REFRESH_TOKEN", "BLOG_ID"))},
        "search_console": {"status": status(("BLOGGER_CLIENT_ID", "BLOGGER_CLIENT_SECRET", "BLOGGER_REFRESH_TOKEN")), "note": "بيانات OAuth موجودة لا تثبت نطاق Search Console؛ يلزم اختبار قراءة فعلي."},
        "google_cloud_gemini": {"status": status(("GEMINI_API_KEY",))},
        "cloudflare": {"status": status(("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN")), "paid_video_enabled": str(env.get("ENABLE_CLOUDFLARE_VIDEO", "")).strip().lower() in ("1", "true", "yes", "on")},
        "huggingface": {"status": status(("HF_TOKEN",), ("HUGGINGFACEHUB_API_TOKEN",))},
        "openrouter": {"status": status(("OPENROUTER_API_KEY",))},
        "telegram": {"status": status(("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"))},
        "google_analytics": {"status": status(("GA4_PROPERTY_ID", "GA4_ACCESS_TOKEN"), ("GOOGLE_APPLICATION_CREDENTIALS",))},
        "google_drive": {"status": bridge, "note": "يعتمد على جسر Google المشترك؛ صلاحية Drive تحتاج اختباراً منفصلاً."},
        "gmail": {"status": bridge, "note": "يعتمد على جسر Google المشترك؛ صلاحية Gmail تحتاج اختباراً منفصلاً."},
        "youtube": {"status": status(("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"), ("YOUTUBE_API_KEY",))},
        "paid_gemini_image_generation_enabled": str(env.get("ENABLE_PAID_GEMINI_IMAGE_GENERATION", "")).strip().lower() in ("1", "true", "yes", "on")
    }
