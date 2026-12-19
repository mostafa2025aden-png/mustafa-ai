# Production security configuration

Before deploying the hardened owner-login flow, configure these environment variables in the hosting service:

- `OWNER_PASSWORD`: a strong, unique owner login password. The application no longer ships with a default password.
- `SECRET_KEY`: a long random value used to sign Flask sessions. Keep it stable between deploys and never commit it.
- `CRON_SECRET`: a separate long random secret for scheduled calls to `/auto_post`, `/update_gold`, and `/setup_telegram`. Send it in the `X-Cron-Secret` header where the scheduler supports custom headers. The legacy `?key=` query parameter is accepted only when it matches this secret.
- `GOOGLE_BRIDGE_SECRET`: a strong shared secret matching the Google Apps Script / Google Workspace bridge. The application no longer falls back to a hard-coded value.
- `COOKIE_SECURE=true`: keep secure session cookies enabled when served over HTTPS.
- `MAX_UPLOAD_BYTES`: optional upload cap in bytes; defaults to 20 MiB.

Do not reuse the owner password as the cron secret. Do not put secrets in source code, GitHub commits, screenshots, or public URLs.

The public `/health` endpoint now returns only a minimal status. Detailed integration-presence flags are visible only to an authenticated owner. Diagnostic ADK/MCP endpoints require the owner session.

The built-in login throttling is process-local. For multi-instance production deployments, also enable host-level rate limiting or a shared rate-limit store.
