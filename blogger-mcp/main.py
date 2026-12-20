import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any
from urllib.parse import urlencode

from fastmcp import FastMCP
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Mount, Route

SCOPES = ["https://www.googleapis.com/auth/blogger"]
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
MCP_SECRET = os.getenv("MCP_SECRET", "")
BLOG_ID = os.getenv("BLOG_ID", "")

mcp = FastMCP("Mustafa Blogger MCP")


def _require_env(*names: str) -> None:
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))


def _credentials() -> Credentials:
    _require_env("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
        token_uri=GOOGLE_TOKEN_URI,
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return creds


def _blogger():
    return build("blogger", "v3", credentials=_credentials(), cache_discovery=False)


def _blog_id(blog_id: str | None = None) -> str:
    value = blog_id or BLOG_ID
    if not value:
        raise ValueError("BLOG_ID is not configured and no blog_id was supplied.")
    return value


@mcp.tool
def list_blogs() -> dict[str, Any]:
    """List Blogger blogs accessible to the connected Google account."""
    result = _blogger().blogs().listByUser(userId="self").execute()
    return {"items": result.get("items", []), "count": len(result.get("items", []))}


@mcp.tool
def list_posts(blog_id: str | None = None, max_results: int = 50, status: list[str] | None = None) -> dict[str, Any]:
    """List posts from a Blogger blog. Status can include LIVE, DRAFT, or SCHEDULED."""
    if not 1 <= max_results <= 500:
        raise ValueError("max_results must be between 1 and 500.")
    kwargs: dict[str, Any] = {"blogId": _blog_id(blog_id), "maxResults": max_results, "fetchBodies": True}
    if status:
        kwargs["status"] = status
    result = _blogger().posts().list(**kwargs).execute()
    return {"items": result.get("items", []), "nextPageToken": result.get("nextPageToken")}


@mcp.tool
def search_posts(query: str, blog_id: str | None = None, max_results: int = 50) -> dict[str, Any]:
    """Search a blog's posts by Blogger query string."""
    if not query.strip():
        raise ValueError("query must not be empty.")
    if not 1 <= max_results <= 500:
        raise ValueError("max_results must be between 1 and 500.")
    result = _blogger().posts().search(blogId=_blog_id(blog_id), q=query, fetchBodies=True).execute()
    items = result.get("items", [])[:max_results]
    return {"items": items, "count": len(items)}


@mcp.tool
def create_draft(title: str, content: str, labels: list[str] | None = None, blog_id: str | None = None) -> dict[str, Any]:
    """Create a Blogger draft. This does not publish it."""
    if not title.strip() or not content.strip():
        raise ValueError("title and content are required.")
    body: dict[str, Any] = {"kind": "blogger#post", "title": title, "content": content}
    if labels:
        body["labels"] = labels
    result = _blogger().posts().insert(blogId=_blog_id(blog_id), body=body, isDraft=True).execute()
    return result


@mcp.tool
def publish_post(post_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Publish an existing Blogger draft by its post ID."""
    if not post_id.strip():
        raise ValueError("post_id is required.")
    return _blogger().posts().publish(blogId=_blog_id(blog_id), postId=post_id).execute()


@mcp.tool
def update_post(post_id: str, title: str | None = None, content: str | None = None,
                labels: list[str] | None = None, blog_id: str | None = None) -> dict[str, Any]:
    """Update title, content, and/or labels on an existing Blogger post."""
    if not post_id.strip():
        raise ValueError("post_id is required.")
    changes: dict[str, Any] = {"kind": "blogger#post", "id": post_id}
    if title is not None:
        changes["title"] = title
    if content is not None:
        changes["content"] = content
    if labels is not None:
        changes["labels"] = labels
    if len(changes) == 2:
        raise ValueError("At least one of title, content, or labels must be supplied.")
    return _blogger().posts().patch(blogId=_blog_id(blog_id), postId=post_id, body=changes).execute()


class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: StarletteRequest, call_next):
        if request.url.path == "/mcp" or request.url.path.startswith("/mcp/"):
            expected = os.getenv("MCP_SECRET", "")
            supplied = request.headers.get("authorization", "")
            token = supplied[7:] if supplied.lower().startswith("bearer ") else ""
            if not expected or not token or not hmac.compare_digest(token, expected):
                return JSONResponse({"error": "Unauthorized"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
        return await call_next(request)


def _oauth_flow(state: str | None = None) -> Flow:
    _require_env("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI")
    client_config = {
        "web": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "auth_uri": GOOGLE_AUTH_URI,
            "token_uri": GOOGLE_TOKEN_URI,
            "redirect_uris": [os.environ["GOOGLE_REDIRECT_URI"]],
        }
    }
    # This is a confidential Google OAuth Web client. Do not request PKCE:
    # the callback creates a new Flow instance and therefore has no verifier
    # from the authorization request. Explicitly disable verifier generation.
    return Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        redirect_uri=os.environ["GOOGLE_REDIRECT_URI"],
        autogenerate_code_verifier=False,
    )


def _sign_state(payload: str) -> str:
    key = os.getenv("MCP_SECRET", "").encode()
    signature = hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()
    return payload + "." + signature


def _verify_state(value: str) -> bool:
    try:
        payload, signature = value.rsplit(".", 1)
        expected = hmac.new(os.getenv("MCP_SECRET", "").encode(), payload.encode(), hashlib.sha256).hexdigest()
        timestamp = int(payload.split(":", 1)[0])
        return hmac.compare_digest(signature, expected) and abs(time.time() - timestamp) < 600
    except (ValueError, TypeError):
        return False


async def auth_google(request: StarletteRequest):
    _require_env("MCP_SECRET", "GOOGLE_REDIRECT_URI")
    state = _sign_state(f"{int(time.time())}:{secrets.token_urlsafe(24)}")
    flow = _oauth_flow()
    url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes=False,
        scope=SCOPES,
        state=state,
    )
    return RedirectResponse(url)


async def auth_google_callback(request: StarletteRequest):
    state = request.query_params.get("state", "")
    if not _verify_state(state):
        return JSONResponse({"error": "Invalid or expired OAuth state."}, status_code=400)
    if request.query_params.get("error"):
        return JSONResponse({"error": "Google authorization was not completed."}, status_code=400)
    flow = _oauth_flow(state=state)
    try:
        try:
            # Keep the token request scope identical to the single Blogger scope
            # used in the authorization request.
            flow.fetch_token(authorization_response=str(request.url), scope=SCOPES)
        except Exception as exc:
            # Some google-auth/oauthlib versions can raise Warning after the
            # token response has already populated credentials. Treat that as
            # success when either token was actually received.
            credentials = getattr(flow, "credentials", None)
            if not credentials or not (credentials.token or credentials.refresh_token):
                raise
            import logging
            logging.getLogger("mustafa_blogger_mcp.oauth").warning(
                "OAuth fetch_token raised %s after credentials were populated; "
                "continuing because token material was received.",
                type(exc).__name__,
            )

        refresh_token = flow.credentials.refresh_token
        if not refresh_token:
            return HTMLResponse(
                "<h2>Authorization completed, but Google returned no refresh token</h2>"
                "<p>The access token was received. Revoke this app's access in Google Account permissions, "
                "then retry /auth/google with consent if a refresh token is still required.</p>",
                status_code=400,
            )
        # The token is returned once for the owner to put directly into Render's encrypted environment.
        safe_token = json.dumps(refresh_token)[1:-1]
        return HTMLResponse(
            "<h2>Google authorization successful</h2>"
            "<p>Copy this refresh token now and save it as GOOGLE_REFRESH_TOKEN in this Render service's Environment settings. "
            "It is not written to source code or persistent application storage.</p>"
            f"<textarea rows='4' style='width:100%' readonly>{safe_token}</textarea>"
            "<p>After saving the variable, redeploy the service and remove this page from browser history.</p>"
        )
    except Exception as exc:
        # Log the exception class and a sanitized message, never token/code/client-secret material.
        import logging
        import re

        exception_class = type(exc).__name__
        exception_text = str(exc) or "(empty exception message)"
        exception_text = re.sub(
            r"(?i)\\b(access_token|refresh_token|client_secret|client_id|code|authorization)\\b"
            r"(\\s*[:=]\\s*)[^\\s&,;]+",
            r"\\1\\2[REDACTED]",
            exception_text,
        )
        exception_text = re.sub(r"https?://[^\\s]+", "[URL_REDACTED]", exception_text)[:500]
        google_error = getattr(exc, "error", None)
        google_description = getattr(exc, "description", None)
        response = getattr(exc, "response", None)
        status_code = getattr(response, "status_code", None)
        if response is not None:
            try:
                payload = response.json()
                if isinstance(payload, dict):
                    google_error = google_error or payload.get("error")
                    google_description = google_description or payload.get("error_description")
            except Exception:
                pass
        safe_error = re.sub(r"[^A-Za-z0-9_.-]", "", str(google_error or exception_class))[:80] or "oauth_exchange_error"
        safe_description = str(google_description or exception_text)
        safe_description = re.sub(
            r"(?i)\\b(access_token|refresh_token|client_secret|client_id|code|authorization)\\b"
            r"(\\s*[:=]\\s*)[^\\s&,;]+",
            r"\\1\\2[REDACTED]",
            safe_description,
        )
        safe_description = re.sub(r"https?://[^\\s]+", "[URL_REDACTED]", safe_description)[:500]
        logging.getLogger("mustafa_blogger_mcp.oauth").exception(
            "Google OAuth token exchange failed: exception_class=%s exception_text=%s "
            "google_error=%s http_status=%s description=%s",
            exception_class, exception_text, safe_error, status_code, safe_description,
        )
        return JSONResponse({
            "error": "Google OAuth token exchange failed.",
            "exception_class": exception_class,
            "exception_text": exception_text,
            "google_error": safe_error,
            "google_description": safe_description,
            "http_status": status_code,
        }, status_code=400)


async def health(request: StarletteRequest):
    return JSONResponse({"ok": True, "service": "mustafa-blogger-mcp"})


_mcp_app = mcp.http_app(path="/mcp")
_mcp_app.add_middleware(BearerAuthMiddleware)
app = Starlette(routes=[
    Route("/health", health, methods=["GET"]),
    Route("/auth/google", auth_google, methods=["GET"]),
    Route("/auth/google/callback", auth_google_callback, methods=["GET"]),
    Mount("/", app=_mcp_app),
])
