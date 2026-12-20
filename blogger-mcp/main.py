import base64
import hashlib
import html
import hmac
import json
import os
import re
import secrets
import time
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from fastmcp import FastMCP
from google.auth.transport.requests import AuthorizedSession, Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Mount, Route

SCOPES = ["https://www.googleapis.com/auth/blogger", "https://www.googleapis.com/auth/webmasters"]
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
MCP_SECRET = os.getenv("MCP_SECRET", "")
BLOG_ID = os.getenv("BLOG_ID", "")

mcp = FastMCP("Mustafa Blogger MCP", stateless_http=True, json_response=True)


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
def api_request(
    api: str,
    method: str,
    path: str,
    query: dict[str, Any] | None = None,
    body: dict[str, Any] | list[Any] | None = None,
) -> dict[str, Any]:
    """Call an official Blogger API v3 or Search Console API v3 endpoint using the connected Google account. api must be blogger or search_console; method must be GET, POST, PUT, or DELETE; path must be a relative API path under the selected API prefix. Returns the HTTP status and parsed response body. Search Console access requires Google reauthorization with the webmasters scope."""
    api_key = api.strip().lower()
    method_key = method.strip().upper()
    if api_key == "blogger":
        base = "https://blogger.googleapis.com"
        prefix = "/blogger/v3/"
    elif api_key in {"search_console", "search-console", "searchconsole"}:
        base = "https://www.googleapis.com"
        prefix = "/webmasters/v3/"
    else:
        raise ValueError("api must be 'blogger' or 'search_console'.")
    if method_key not in {"GET", "POST", "PUT", "DELETE"}:
        raise ValueError("method must be GET, POST, PUT, or DELETE.")
    if not isinstance(path, str) or not path.startswith(prefix) or path.startswith("//") or "?" in path or "#" in path:
        raise ValueError(f"path must begin with {prefix}.")
    if ".." in path.split("/") or "\\" in path or any(ord(ch) < 32 for ch in path):
        raise ValueError("path contains invalid path segments or characters.")
    if query is not None and not isinstance(query, dict):
        raise ValueError("query must be an object.")
    if body is not None and not isinstance(body, (dict, list)):
        raise ValueError("body must be a JSON object or array.")
    session = AuthorizedSession(_credentials())
    response = session.request(
        method_key, base + path, params=query or {},
        json=body if method_key in {"POST", "PUT"} else None, timeout=45,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = response.text
    return {"status_code": response.status_code, "body": payload}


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




# Minimal stateless MCP-compatible OAuth 2.1 authorization server.
# Client registrations, login transactions, and authorization codes are signed
# with MCP_SECRET and carry their own expiry; no process-local OAuth state is used.
_OAUTH_ACCESS_TTL = 3600
_OAUTH_CODE_TTL = 300
_OAUTH_LOGIN_TTL = 300


def _b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64u(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _oauth_base(request: StarletteRequest) -> str:
    return str(request.base_url).rstrip("/")


def _oauth_resource(request: StarletteRequest) -> str:
    return _oauth_base(request) + "/mcp"


def _oauth_signing_key() -> bytes:
    _require_env("MCP_SECRET")
    return hashlib.sha256(("mustafa-blogger-mcp-oauth-v1:" + os.environ["MCP_SECRET"]).encode()).digest()


def _signed_payload_encode(payload: dict[str, Any], purpose: str) -> str:
    body = _b64u(json.dumps({"purpose": purpose, **payload}, separators=(",", ":"), sort_keys=True).encode())
    signature = hmac.new(_oauth_signing_key(), (purpose + "." + body).encode(), hashlib.sha256).digest()
    return body + "." + _b64u(signature)


def _signed_payload_decode(value: str, purpose: str) -> dict[str, Any] | None:
    try:
        body, signature = value.split(".", 1)
        expected = hmac.new(_oauth_signing_key(), (purpose + "." + body).encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_unb64u(signature), expected):
            return None
        payload = json.loads(_unb64u(body))
        if not isinstance(payload, dict) or payload.get("purpose") != purpose:
            return None
        if not isinstance(payload.get("exp"), int) or payload["exp"] <= int(time.time()):
            return None
        return payload
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def _client_from_id(client_id: str) -> dict[str, Any] | None:
    client = _signed_payload_decode(client_id, "oauth-client")
    if not client:
        return None
    redirects = client.get("redirect_uris")
    if not isinstance(redirects, list) or not redirects:
        return None
    if any(not isinstance(uri, str) or not _valid_redirect_uri(uri) for uri in redirects):
        return None
    return client


def _jwt_encode(claims: dict[str, Any]) -> str:
    header = _b64u(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64u(json.dumps(claims, separators=(",", ":")).encode())
    signing_input = header + "." + payload
    signature = hmac.new(_oauth_signing_key(), signing_input.encode(), hashlib.sha256).digest()
    return signing_input + "." + _b64u(signature)


def _jwt_decode(token: str, issuer: str, audience: str) -> dict[str, Any] | None:
    try:
        header, payload, signature = token.split(".")
        signing_input = header + "." + payload
        expected = hmac.new(_oauth_signing_key(), signing_input.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_unb64u(signature), expected):
            return None
        header_data = json.loads(_unb64u(header))
        claims = json.loads(_unb64u(payload))
        now = int(time.time())
        if header_data != {"alg": "HS256", "typ": "JWT"}:
            return None
        if claims.get("iss") != issuer or claims.get("aud") != audience:
            return None
        if not isinstance(claims.get("exp"), int) or claims["exp"] <= now:
            return None
        if not isinstance(claims.get("iat"), int) or claims["iat"] > now + 30:
            return None
        if claims.get("scope") != "blogger":
            return None
        return claims
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def _valid_redirect_uri(uri: str) -> bool:
    try:
        parsed = urlsplit(uri)
        host = (parsed.hostname or "").lower()
        return (
            parsed.scheme == "https"
            and (host == "chatgpt.com" or host.endswith(".chatgpt.com"))
            and parsed.username is None
            and parsed.password is None
            and not parsed.fragment
        )
    except ValueError:
        return False


def _oauth_error(error: str, description: str, status: int = 400) -> JSONResponse:
    return JSONResponse(
        {"error": error, "error_description": description},
        status_code=status,
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )

async def oauth_protected_resource(request: StarletteRequest):
    base = _oauth_base(request)
    return JSONResponse({
        "resource": base + "/mcp",
        "authorization_servers": [base],
        "scopes_supported": ["blogger"],
        "bearer_methods_supported": ["header"],
    }, headers={"Cache-Control": "public, max-age=300"})


async def oauth_authorization_server(request: StarletteRequest):
    base = _oauth_base(request)
    return JSONResponse({
        "issuer": base,
        "authorization_endpoint": base + "/oauth/authorize",
        "token_endpoint": base + "/oauth/token",
        "registration_endpoint": base + "/oauth/register",
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code"],
        "token_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": ["blogger"],
        "authorization_response_iss_parameter_supported": True,
    }, headers={"Cache-Control": "public, max-age=300"})


async def oauth_register(request: StarletteRequest):
    try:
        data = await request.json()
    except Exception:
        return _oauth_error("invalid_client_metadata", "A JSON client metadata object is required.")
    if not isinstance(data, dict):
        return _oauth_error("invalid_client_metadata", "A JSON client metadata object is required.")
    redirects = data.get("redirect_uris")
    if not isinstance(redirects, list) or not redirects or any(
        not isinstance(uri, str) or not _valid_redirect_uri(uri) for uri in redirects
    ):
        return _oauth_error("invalid_redirect_uri", "redirect_uris must be HTTPS URLs on chatgpt.com.")
    now = int(time.time())
    client_id = _signed_payload_encode({
        "client_name": str(data.get("client_name") or "MCP Client")[:120],
        "redirect_uris": redirects,
        "iat": now,
        "exp": now + 10 * 365 * 24 * 3600,
    }, "oauth-client")
    return JSONResponse({
        "client_id": client_id,
        "client_id_issued_at": now,
        "client_name": str(data.get("client_name") or "MCP Client")[:120],
        "redirect_uris": redirects,
        "grant_types": ["authorization_code"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
    }, status_code=201, headers={"Cache-Control": "no-store"})


async def oauth_authorize(request: StarletteRequest):
    q = request.query_params
    client_id = q.get("client_id", "")
    redirect_uri = q.get("redirect_uri", "")
    response_type = q.get("response_type", "")
    challenge = q.get("code_challenge", "")
    method = q.get("code_challenge_method", "")
    state = q.get("state", "")
    # ChatGPT may reuse a client_id issued before this server's stateless
    # registration change. Treat client_id as an opaque identifier; security
    # comes from the MCP_SECRET login, strict redirect allowlist, and PKCE S256.
    if not client_id or len(client_id) > 2048:
        return _oauth_error("invalid_request", "A valid client_id value is required.")
    if not _valid_redirect_uri(redirect_uri):
        return _oauth_error("invalid_request", "redirect_uri must be an HTTPS URL on chatgpt.com.")
    if response_type != "code" or method != "S256" or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", challenge):
        return _oauth_error("invalid_request", "Authorization code flow with PKCE S256 is required.")
    resource = q.get("resource") or _oauth_resource(request)
    if resource != _oauth_resource(request):
        return _oauth_error("invalid_target", "The requested resource is not this MCP server.")
    tx = _signed_payload_encode({
        "client_id": client_id, "redirect_uri": redirect_uri, "challenge": challenge,
        "state": state, "resource": resource, "scope": "blogger",
        "exp": int(time.time()) + _OAUTH_LOGIN_TTL,
    }, "oauth-login")
    action = html.escape(_oauth_base(request) + "/oauth/authorize", quote=True)
    return HTMLResponse(
        "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Mustafa Blogger MCP sign in</title></head><body style='font:16px sans-serif;max-width:420px;margin:48px auto;padding:16px'>"
        "<h2>تسجيل الدخول إلى Mustafa Blogger MCP</h2>"
        "<p>أدخل كلمة سر MCP_SECRET للسماح لهذا العميل بالوصول إلى أدوات Blogger.</p>"
        f"<form method='post' action='{action}'>"
        f"<input type='hidden' name='transaction' value='{html.escape(tx, quote=True)}'>"
        "<label for='secret'>MCP_SECRET</label><br>"
        "<input id='secret' name='secret' type='password' autocomplete='current-password' required "
        "style='box-sizing:border-box;width:100%;padding:12px;margin:10px 0'>"
        "<button type='submit' style='padding:10px 18px'>متابعة</button></form></body></html>",
        headers={"Cache-Control": "no-store"})


async def oauth_authorize_submit(request: StarletteRequest):
    try:
        raw = (await request.body()).decode("utf-8")
        form = {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True).items()}
    except Exception:
        return _oauth_error("invalid_request", "Invalid form submission.")
    record = _signed_payload_decode(form.get("transaction", ""), "oauth-login")
    secret = form.get("secret", "")
    if not record:
        return HTMLResponse("<h2>انتهت جلسة التفويض. أعد المحاولة من ChatGPT.</h2>", status_code=400)
    expected = os.getenv("MCP_SECRET", "")
    if not expected or not hmac.compare_digest(secret.encode(), expected.encode()):
        return HTMLResponse(
            "<h2>كلمة السر غير صحيحة</h2><p>ارجع وأعد بدء التفويض.</p>",
            status_code=401, headers={"Cache-Control": "no-store"},
        )
    code = _signed_payload_encode({
        "client_id": record["client_id"], "redirect_uri": record["redirect_uri"],
        "challenge": record["challenge"], "state": record["state"],
        "resource": record["resource"], "scope": record["scope"],
        "exp": int(time.time()) + _OAUTH_CODE_TTL,
    }, "oauth-code")
    separator = "&" if urlsplit(record["redirect_uri"]).query else "?"
    location = record["redirect_uri"] + separator + urlencode({"code": code, "state": record["state"], "iss": _oauth_base(request)})
    return RedirectResponse(location, status_code=302, headers={"Cache-Control": "no-store"})


async def oauth_token(request: StarletteRequest):
    try:
        raw = (await request.body()).decode("utf-8")
        form = {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True).items()}
    except Exception:
        return _oauth_error("invalid_request", "Invalid token request.")
    if form.get("grant_type") != "authorization_code":
        return _oauth_error("unsupported_grant_type", "Only authorization_code is supported.")
    record = _signed_payload_decode(form.get("code", ""), "oauth-code")
    if not record:
        return _oauth_error("invalid_grant", "The authorization code is invalid or expired.")
    if form.get("client_id") != record["client_id"] or form.get("redirect_uri") != record["redirect_uri"]:
        return _oauth_error("invalid_grant", "client_id or redirect_uri does not match the authorization request.")
    verifier = form.get("code_verifier", "")
    if not re.fullmatch(r"[A-Za-z0-9._~-]{43,128}", verifier):
        return _oauth_error("invalid_grant", "A valid PKCE code_verifier is required.")
    calculated = _b64u(hashlib.sha256(verifier.encode()).digest())
    if not hmac.compare_digest(calculated, record["challenge"]):
        return _oauth_error("invalid_grant", "PKCE verification failed.")
    now = int(time.time())
    token = _jwt_encode({
        "iss": _oauth_base(request), "sub": record["client_id"], "aud": record["resource"],
        "iat": now, "exp": now + _OAUTH_ACCESS_TTL, "jti": secrets.token_urlsafe(16),
        "client_id": record["client_id"], "scope": record["scope"],
    })
    return JSONResponse({
        "access_token": token, "token_type": "Bearer", "expires_in": _OAUTH_ACCESS_TTL,
        "scope": record["scope"],
    }, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})




class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: StarletteRequest, call_next):
        if request.url.path == "/mcp" or request.url.path.startswith("/mcp/"):
            supplied = request.headers.get("authorization", "")
            token = supplied[7:] if supplied.lower().startswith("bearer ") else ""
            issuer = _oauth_base(request)
            claims = _jwt_decode(token, issuer, _oauth_resource(request)) if token else None
            if not claims:
                metadata = issuer + "/.well-known/oauth-protected-resource/mcp"
                return JSONResponse(
                    {"error": "Unauthorized", "error_description": "A valid OAuth access token is required."},
                    status_code=401,
                    headers={"WWW-Authenticate": f'Bearer resource_metadata="{metadata}"'},
                )
            request.scope["oauth_claims"] = claims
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
        include_granted_scopes="false",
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
            flow.fetch_token(authorization_response=str(request.url))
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
app = Starlette(lifespan=_mcp_app.lifespan, routes=[
    Route("/.well-known/oauth-protected-resource/mcp", oauth_protected_resource, methods=["GET"]),
    Route("/.well-known/oauth-protected-resource", oauth_protected_resource, methods=["GET"]),
    Route("/.well-known/oauth-authorization-server", oauth_authorization_server, methods=["GET"]),
    Route("/oauth/register", oauth_register, methods=["POST"]),
    Route("/oauth/authorize", oauth_authorize, methods=["GET"]),
    Route("/oauth/authorize", oauth_authorize_submit, methods=["POST"]),
    Route("/oauth/token", oauth_token, methods=["POST"]),
    Route("/health", health, methods=["GET"]),
    Route("/auth/google", auth_google, methods=["GET"]),
    Route("/auth/google/callback", auth_google_callback, methods=["GET"]),
    Mount("/", app=_mcp_app),
])
