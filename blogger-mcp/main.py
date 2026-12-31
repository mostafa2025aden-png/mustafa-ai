import base64
from contextlib import asynccontextmanager
import contextvars
import hashlib
import html
import hmac
import json
import os
import re
import sys
import secrets
import time
from datetime import date, timedelta
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urlsplit

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
from policy_engine import (authorize_tool, normalize_scopes, required_scope_for_tool,
                           OWNER, CLIENT_PRO, CLIENT_BASIC, OAUTH_SCOPES, OWNER_SCOPES)
import tenant_store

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
from agrenting_worker import AgrentingWorker

SCOPES = [
    "https://www.googleapis.com/auth/blogger",
    "https://www.googleapis.com/auth/webmasters",
    "https://www.googleapis.com/auth/gmail.send",
]
GOOGLE_AUTH_URI = "https://accounts.google.com/o/oauth2/auth"
GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
REDIRECT_URI = "https://mustafa-blogger-mcp.onrender.com/auth/google/callback"
MCP_SECRET = os.getenv("MCP_SECRET", "")
_REQUEST_IDENTITY = contextvars.ContextVar("mustafa_mcp_identity", default=None)

mcp = FastMCP("Mustafa Blogger MCP", stateless_http=True, json_response=True)


def _require_env(*names: str) -> None:
    missing = [name for name in names if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))


def _credentials() -> Credentials:
    identity = _REQUEST_IDENTITY.get()
    if identity and identity.get("role") != OWNER:
        tenant_id = str(identity.get("tenant_id") or "")
        refresh_token = tenant_store.get_tenant_refresh_token(tenant_id)
        _require_env("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET")
    else:
        _require_env("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
        refresh_token = os.environ["GOOGLE_REFRESH_TOKEN"]
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=GOOGLE_TOKEN_URI,
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
    )
    # Do not send a scope parameter on refresh: Google refresh tokens retain
    # the scopes granted during consent, and a changed scope set can trigger
    # invalid_scope. SCOPES is requested only in the interactive OAuth flow.
    creds.refresh(Request())
    return creds


def _blogger():
    return build("blogger", "v3", credentials=_credentials(), cache_discovery=False)


def _blog_id(blog_id: str | None = None) -> str:
    identity = _REQUEST_IDENTITY.get()
    if identity and identity.get("role") != OWNER:
        allowed = {str(x) for x in identity.get("allowed_blog_ids", [])}
        requested = str(blog_id or "").strip()
        if requested and requested not in allowed:
            raise PermissionError("The requested Blogger blog is not assigned to this tenant.")
        if requested:
            return requested
        if len(allowed) == 1:
            return next(iter(allowed))
        raise ValueError("Select one of the Blogger blogs assigned to this tenant.")
    if blog_id and blog_id.strip():
        return blog_id.strip()
    result = _blogger().blogs().listByUser(userId="self").execute()
    blogs = result.get("items", [])
    if not blogs:
        raise ValueError("No Blogger blogs are available to the connected Google account.")
    if len(blogs) == 1:
        return str(blogs[0]["id"])
    choices = [
        {"name": item.get("name", "Untitled blog"), "id": str(item.get("id", ""))}
        for item in blogs
    ]
    raise ValueError(
        "More than one Blogger blog is available. Specify blog_id to choose one. "
        f"Available blogs: {choices}"
    )


@mcp.tool
def api_request(
    method: str,
    path: str,
    query: dict[str, Any] | None = None,
    body: dict[str, Any] | list[Any] | None = None,
) -> dict[str, Any]:
    """Call an official Blogger API v3 endpoint using the connected Google account. Supports GET, POST, PUT, and DELETE; path must begin with /v3/. Search Console is intentionally deferred until its OAuth scope is added with the next grouped Google consent."""
    method_key = method.strip().upper()
    prefix = "/v3/"
    base = "https://blogger.googleapis.com"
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
    response = AuthorizedSession(_credentials()).request(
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






# Extended Blogger management tools. All content mutations use official Blogger API v3.
def _all_posts(blog_id: str, max_posts: int = 2000) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    token = None
    while len(items) < max_posts:
        kwargs: dict[str, Any] = {"blogId": blog_id, "maxResults": min(500, max_posts - len(items)), "fetchBodies": True}
        if token:
            kwargs["pageToken"] = token
        result = _blogger().posts().list(**kwargs).execute()
        items.extend(result.get("items", []))
        token = result.get("nextPageToken")
        if not token:
            break
    return items[:max_posts]


@mcp.tool
def delete_post(post_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Permanently delete a Blogger post using the official Blogger API."""
    _blogger().posts().delete(blogId=_blog_id(blog_id), postId=post_id).execute()
    return {"deleted": True, "post_id": post_id}


@mcp.tool
def schedule_post(post_id: str, publish_date: str, blog_id: str | None = None) -> dict[str, Any]:
    """Schedule an existing Blogger draft using posts.publish with an RFC3339 future publishDate."""
    if not post_id.strip() or not publish_date.strip():
        raise ValueError("post_id and publish_date are required.")
    return _blogger().posts().publish(
        blogId=_blog_id(blog_id), postId=post_id, publishDate=publish_date
    ).execute()


@mcp.tool
def upload_image(image_url: str, alt_text: str = "") -> dict[str, Any]:
    """Blogger API v3 has no official media-upload endpoint. This helper does not upload bytes; it returns safe HTML to embed an image already hosted at a public HTTPS URL."""
    parsed = urlsplit(image_url.strip())
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("image_url must be a public HTTPS URL.")
    escaped_url = html.escape(image_url.strip(), quote=True)
    escaped_alt = html.escape(alt_text, quote=True)
    return {
        "uploaded": False,
        "supported": False,
        "reason": "Blogger API v3 does not expose an image/media upload method.",
        "alternative": "Upload the image to an image host you control, then embed its HTTPS URL in post HTML.",
        "html": f'<img src="{escaped_url}" alt="{escaped_alt}" loading="lazy">',
    }


@mcp.tool
def revert_to_draft(post_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Revert a published or scheduled Blogger post to draft using the official posts.revert method."""
    return _blogger().posts().revert(blogId=_blog_id(blog_id), postId=post_id).execute()


@mcp.tool
def list_pages(blog_id: str | None = None, max_results: int = 50) -> dict[str, Any]:
    """List static pages in a Blogger blog."""
    result = _blogger().pages().list(blogId=_blog_id(blog_id), maxResults=max_results).execute()
    return {"items": result.get("items", []), "nextPageToken": result.get("nextPageToken")}


@mcp.tool
def create_page(title: str, content: str, blog_id: str | None = None) -> dict[str, Any]:
    """Create a Blogger static page using pages.insert."""
    if not title.strip() or not content.strip():
        raise ValueError("title and content are required.")
    return _blogger().pages().insert(
        blogId=_blog_id(blog_id), body={"kind": "blogger#page", "title": title, "content": content}
    ).execute()


@mcp.tool
def update_page(page_id: str, title: str | None = None, content: str | None = None,
                blog_id: str | None = None) -> dict[str, Any]:
    """Patch the title and/or content of a Blogger static page."""
    changes: dict[str, Any] = {"kind": "blogger#page", "id": page_id}
    if title is not None:
        changes["title"] = title
    if content is not None:
        changes["content"] = content
    if len(changes) == 2:
        raise ValueError("Supply title and/or content.")
    return _blogger().pages().patch(
        blogId=_blog_id(blog_id), pageId=page_id, body=changes
    ).execute()


@mcp.tool
def delete_page(page_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Permanently delete a Blogger static page."""
    _blogger().pages().delete(blogId=_blog_id(blog_id), pageId=page_id).execute()
    return {"deleted": True, "page_id": page_id}


@mcp.tool
def list_comments(blog_id: str | None = None, post_id: str | None = None,
                  max_results: int = 100, status: str | None = None) -> dict[str, Any]:
    """List comments for one post, or across the whole blog when post_id is omitted."""
    service = _blogger().comments()
    kwargs: dict[str, Any] = {"blogId": _blog_id(blog_id), "maxResults": max_results}
    if status:
        kwargs["status"] = status
    if post_id:
        result = service.list(postId=post_id, **kwargs).execute()
    else:
        result = service.listByBlog(**kwargs).execute()
    return {"items": result.get("items", []), "nextPageToken": result.get("nextPageToken")}


@mcp.tool
def approve_comment(post_id: str, comment_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Approve a Blogger comment (official comments.approve endpoint)."""
    return _blogger().comments().approve(
        blogId=_blog_id(blog_id), postId=post_id, commentId=comment_id
    ).execute()


@mcp.tool
def delete_comment(post_id: str, comment_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Delete a Blogger comment by ID."""
    _blogger().comments().delete(
        blogId=_blog_id(blog_id), postId=post_id, commentId=comment_id
    ).execute()
    return {"deleted": True, "comment_id": comment_id}


@mcp.tool
def mark_spam(post_id: str, comment_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Mark a Blogger comment as spam using the official comments.markAsSpam endpoint."""
    return _blogger().comments().markAsSpam(
        blogId=_blog_id(blog_id), postId=post_id, commentId=comment_id
    ).execute()


@mcp.tool
def get_stats(blog_id: str | None = None, date_range: list[str] | None = None) -> dict[str, Any]:
    """Get real Google Search performance metrics (clicks, impressions, CTR, average position) from Search Console. date_range accepts all, 30days, 7days, or [startDate, endDate]."""
    resolved_blog_id = _blog_id(blog_id)
    blog = _blogger().blogs().get(blogId=resolved_blog_id).execute()
    site_url = (blog.get("url") or "").strip()
    if not site_url:
        raise ValueError("The selected Blogger blog has no URL; cannot match its Search Console property.")

    requested = date_range or ["30days"]
    if len(requested) == 2 and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", item) for item in requested):
        start_date, end_date = requested
        range_label = "custom"
    else:
        token = (requested[0] if requested else "30days").strip().lower()
        end = date.today() - timedelta(days=3)  # Search Console data is delayed; avoid incomplete recent days.
        if token == "all":
            start = end - timedelta(days=480)  # Search Analytics retains up to 16 months.
        elif token in ("7days", "7d", "week"):
            start = end - timedelta(days=7)
        elif token in ("30days", "30d", "month"):
            start = end - timedelta(days=30)
        elif token in ("90days", "90d"):
            start = end - timedelta(days=90)
        else:
            raise ValueError("date_range must be all, 7days, 30days, 90days, or [YYYY-MM-DD, YYYY-MM-DD].")
        start_date, end_date, range_label = start.isoformat(), end.isoformat(), token

    endpoint = (
        "https://www.googleapis.com/webmasters/v3/sites/"
        + quote(site_url, safe="")
        + "/searchAnalytics/query"
    )
    response = AuthorizedSession(_credentials()).post(
        endpoint,
        json={"startDate": start_date, "endDate": end_date, "type": "web", "dataState": "final", "rowLimit": 1},
        timeout=45,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {"raw": response.text}
    if not response.ok:
        message = payload.get("error", {}).get("message", "Search Console API request failed.") if isinstance(payload, dict) else "Search Console API request failed."
        raise RuntimeError(f"Search Console statistics failed (HTTP {response.status_code}): {message}")

    rows = payload.get("rows") or []
    clicks = sum(float(row.get("clicks", 0)) for row in rows)
    impressions = sum(float(row.get("impressions", 0)) for row in rows)
    ctr = (clicks / impressions) if impressions else 0.0
    if len(rows) == 1:
        position = float(rows[0].get("position", 0))
    else:
        weighted = sum(float(row.get("position", 0)) * float(row.get("impressions", 0)) for row in rows)
        position = weighted / impressions if impressions else 0.0

    return {
        "source": "Google Search Console Search Analytics API",
        "blog_id": resolved_blog_id,
        "blog_url": site_url,
        "date_range": {"label": range_label, "start_date": start_date, "end_date": end_date},
        "clicks": int(clicks) if clicks.is_integer() else clicks,
        "impressions": int(impressions) if impressions.is_integer() else impressions,
        "ctr": ctr,
        "ctr_percent": round(ctr * 100, 2),
        "average_position": round(position, 2),
        "rows_returned": len(rows),
        "data_state": "final",
        "note": "These are Google organic web-search metrics, not total Blogger page views. Search Console may return no rows when there is no reportable search activity in the selected period.",
    }


@mcp.tool
def request_indexing(url: str, site_url: str, language_code: str = "en-US") -> dict[str, Any]:
    """Inspect a URL's Google Search indexing state through the official Search Console URL Inspection API. Google does not expose a general URL indexing-request endpoint for Blogger pages; this tool reports inspection status and does not claim to submit a crawl request."""
    if not url.strip() or not site_url.strip():
        raise ValueError("url and site_url are required.")
    response = AuthorizedSession(_credentials()).post(
        "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
        json={"inspectionUrl": url.strip(), "siteUrl": site_url.strip(), "languageCode": language_code},
        timeout=45,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {"raw": response.text}
    return {
        "available": response.ok,
        "inspection_performed": response.ok,
        "indexing_request_submitted": False,
        "status_code": response.status_code,
        "result": payload,
        "note": "URL Inspection checks Google's indexed state; it does not submit an indexing request.",
    }


@mcp.tool
def get_post(post_id: str, blog_id: str | None = None) -> dict[str, Any]:
    """Get one Blogger post, including its content."""
    return _blogger().posts().get(
        blogId=_blog_id(blog_id), postId=post_id, fetchBody=True
    ).execute()


@mcp.tool
def list_labels(blog_id: str | None = None, max_posts: int = 2000) -> dict[str, Any]:
    """List distinct labels by collecting labels from Blogger posts; Blogger API has no standalone labels resource."""
    posts = _all_posts(_blog_id(blog_id), max_posts=max_posts)
    labels = sorted({label for post in posts for label in (post.get("labels") or [])}, key=str.casefold)
    return {"items": labels, "count": len(labels), "posts_scanned": len(posts)}


@mcp.tool
def duplicate_post(post_id: str, blog_id: str | None = None, title: str | None = None) -> dict[str, Any]:
    """Duplicate a Blogger post as a new draft, copying its content and labels."""
    bid = _blog_id(blog_id)
    original = _blogger().posts().get(blogId=bid, postId=post_id, fetchBody=True).execute()
    body: dict[str, Any] = {
        "kind": "blogger#post",
        "title": title if title is not None else (original.get("title", "") + " (نسخة)"),
        "content": original.get("content", ""),
    }
    for field in ("labels", "customMetaData", "readerComments", "location"):
        if field in original:
            body[field] = original[field]
    return _blogger().posts().insert(blogId=bid, body=body, isDraft=True).execute()


@mcp.tool
def export_posts(blog_id: str | None = None, max_posts: int = 2000) -> dict[str, Any]:
    """Export Blogger posts as structured JSON, following pagination up to max_posts."""
    if not 1 <= max_posts <= 10000:
        raise ValueError("max_posts must be between 1 and 10000.")
    items = _all_posts(_blog_id(blog_id), max_posts=max_posts)
    return {"items": items, "count": len(items), "truncated_at_limit": len(items) >= max_posts}


class _AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(html.unescape(href))


@mcp.tool
def find_internal_links(post_id: str | None = None, blog_id: str | None = None,
                       max_posts: int = 500) -> dict[str, Any]:
    """Find links in one post or across recent blog posts that point to the same blog hostname."""
    bid = _blog_id(blog_id)
    blog = _blogger().blogs().get(blogId=bid).execute()
    blog_host = (urlsplit(blog.get("url", "")).hostname or "").lower()
    posts = [_blogger().posts().get(blogId=bid, postId=post_id, fetchBody=True).execute()] if post_id else _all_posts(bid, max_posts)
    found = []
    for post in posts:
        parser = _AnchorParser()
        parser.feed(post.get("content", "") or "")
        links = []
        for href in parser.links:
            parsed = urlsplit(href)
            if parsed.scheme in {"http", "https"} and (parsed.hostname or "").lower() == blog_host:
                links.append(href)
        if links:
            found.append({"post_id": post.get("id"), "title": post.get("title"), "links": sorted(set(links))})
    return {"blog_url": blog.get("url"), "items": found, "posts_scanned": len(posts)}


@mcp.tool
def seo_audit(post_id: str | None = None, blog_id: str | None = None,
              max_posts: int = 100) -> dict[str, Any]:
    """Run a lightweight content SEO audit on one Blogger post or recent posts. This is local analysis, not a Google ranking score."""
    bid = _blog_id(blog_id)
    posts = [_blogger().posts().get(blogId=bid, postId=post_id, fetchBody=True).execute()] if post_id else _all_posts(bid, max_posts)
    audits = []
    for post in posts:
        content = post.get("content", "") or ""
        title = post.get("title", "") or ""
        description_available = "searchDescription" in post
        description = post.get("searchDescription", "") or ""
        h1_count = len(re.findall(r"<h1\b", content, flags=re.I))
        headings = len(re.findall(r"<h[1-6]\b", content, flags=re.I))
        images = re.findall(r"<img\b[^>]*>", content, flags=re.I)
        missing_alt = sum(1 for tag in images if not re.search(r"\balt\s*=", tag, flags=re.I))
        links = len(re.findall(r"<a\b[^>]*href\s*=", content, flags=re.I))
        word_count = len(re.findall(r"\b[\w'-]+\b", re.sub(r"<[^>]+>", " ", content)))
        issues = []
        if not title: issues.append("missing_title")
        elif len(title) < 30 or len(title) > 65: issues.append("title_length_outside_30_65")
        if not description_available: issues.append("search_description_not_exposed_by_blogger_api")
        elif not description: issues.append("missing_search_description")
        elif len(description) < 70 or len(description) > 160: issues.append("search_description_length_outside_70_160")
        if h1_count == 0: issues.append("missing_h1")
        if h1_count > 1: issues.append("multiple_h1")
        if not headings: issues.append("no_headings")
        if missing_alt: issues.append("images_missing_alt")
        if word_count < 300: issues.append("short_content_under_300_words")
        audits.append({"post_id": post.get("id"), "title": title, "url": post.get("url"),
                       "word_count": word_count, "heading_count": headings, "h1_count": h1_count,
                       "image_count": len(images), "images_missing_alt": missing_alt,
                       "link_count": links, "search_description": description if description_available else None,
                       "search_description_status": "available" if description_available else "not_exposed_by_blogger_api",
                       "issues": issues})
    return {"items": audits, "posts_audited": len(audits), "note": "Heuristic checks only; not a Google ranking or indexing verdict. Blogger API v3 does not expose the per-post searchDescription field, so that field is reported as unavailable rather than falsely marked missing."}


@mcp.tool
def get_blog_settings(blog_id: str | None = None) -> dict[str, Any]:
    """Get the Blogger blog resource, including settings exposed by Blogger API v3."""
    return _blogger().blogs().get(blogId=_blog_id(blog_id)).execute()


@mcp.tool
def submit_sitemap(site_url: str, sitemap_url: str) -> dict[str, Any]:
    """Submit or update a sitemap for a verified Search Console property using the official Search Console Sitemaps API."""
    if not site_url.strip() or not sitemap_url.strip():
        raise ValueError("site_url and sitemap_url are required.")
    response = AuthorizedSession(_credentials()).put(
        "https://searchconsole.googleapis.com/webmasters/v3/sites/"
        + quote(site_url.strip(), safe="") + "/sitemaps/" + quote(sitemap_url.strip(), safe=""),
        timeout=45,
    )
    if response.status_code == 204:
        payload: Any = {}
    else:
        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text}
    return {
        "available": True,
        "submitted": response.ok,
        "status_code": response.status_code,
        "site_url": site_url,
        "sitemap_url": sitemap_url,
        "result": payload,
    }



# Minimal stateless MCP-compatible OAuth 2.1 authorization server.
# Client registrations, login transactions, and authorization codes are signed
# with MCP_SECRET and carry their own expiry; no process-local OAuth state is used.
_OAUTH_ACCESS_TTL = 3600
_OAUTH_CODE_TTL = 300
_OAUTH_LOGIN_TTL = 300
# Stateless signed refresh credentials survive process restarts and deployments.
# They remain valid for ten years or until MCP_SECRET is rotated.
_OAUTH_REFRESH_TTL = 10 * 365 * 24 * 3600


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
        role = str(claims.get("role") or OWNER).upper()
        if role not in {OWNER, CLIENT_PRO, CLIENT_BASIC}:
            return None
        scopes = normalize_scopes(claims.get("scope"), legacy_owner=(role == OWNER))
        if not scopes:
            return None
        if role != OWNER:
            if not str(claims.get("tenant_id") or "").strip():
                return None
            if not isinstance(claims.get("allowed_blog_ids"), list) or not claims.get("allowed_blog_ids"):
                return None
        claims["role"] = role
        claims["scopes"] = sorted(scopes)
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
        "scopes_supported": sorted(OAUTH_SCOPES | {"blogger"}),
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
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "scopes_supported": sorted(OAUTH_SCOPES | {"blogger"}),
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
        "grant_types": ["authorization_code", "refresh_token"],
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
    requested_scope = q.get("scope", "blogger").strip()
    scopes = normalize_scopes(requested_scope, legacy_owner=True)
    if not scopes:
        return _oauth_error("invalid_scope", "Requested scope contains unsupported permissions.")
    # The legacy blogger alias is retained for OWNER compatibility. Client grants
    # are narrowed after the customer authenticates in the authorization form.
    granted_scope = "blogger" if requested_scope == "blogger" else " ".join(sorted(scopes))
    tx = _signed_payload_encode({
        "client_id": client_id, "redirect_uri": redirect_uri, "challenge": challenge,
        "state": state, "resource": resource, "scope": granted_scope,
        "exp": int(time.time()) + _OAUTH_LOGIN_TTL,
    }, "oauth-login")
    action = html.escape(_oauth_base(request) + "/oauth/authorize", quote=True)
    return HTMLResponse(
        "<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Mustafa Blogger MCP sign in</title></head><body style='font:16px sans-serif;max-width:420px;margin:48px auto;padding:16px'>"
        "<h2>تسجيل الدخول إلى Mustafa Blogger MCP</h2>"
        "<p>سجّل الدخول بحساب العميل. دخول المالك يبقى عبر سر المالك فقط.</p>"
        f"<form method='post' action='{action}'>"
        f"<input type='hidden' name='transaction' value='{html.escape(tx, quote=True)}'>"
        "<label>بريد العميل</label><input name='email' type='email' autocomplete='username'>"
        "<label>كلمة مرور العميل</label><input name='password' type='password' autocomplete='current-password'>"
        "<hr><label>أو سر المالك (OWNER)</label>"
        "<input name='secret' type='password' autocomplete='current-password'>"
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
    identity = None
    if expected and secret and hmac.compare_digest(secret.encode(), expected.encode()):
        identity = {"role": OWNER}
        granted_scope = record["scope"]
    else:
        identity = tenant_store.authenticate(form.get("email", ""), form.get("password", ""))
        if not identity:
            return HTMLResponse(
                "<h2>بيانات دخول العميل غير صحيحة</h2><p>أعد المحاولة.</p>",
                status_code=401, headers={"Cache-Control": "no-store"},
            )
        tenant = tenant_store.tenant_context(identity["tenant_id"])
        if tenant:
            identity["role"] = tenant["role"]
        if not tenant or not tenant.get("allowed_blog_ids"):
            return HTMLResponse(
                "<h2>اربط مدونة Blogger أولاً</h2><p>سجّل الدخول إلى لوحة العميل واربط حساب Google.</p>",
                status_code=403, headers={"Cache-Control": "no-store"},
            )
        requested = record["scope"]
        if requested == "blogger":
            scopes = {"blogger:read", "blogger:write"}
            if tenant["role"] == CLIENT_PRO and tenant["publish_enabled"]:
                scopes.add("blogger:publish")
        else:
            scopes = normalize_scopes(requested, legacy_owner=False)
            scopes &= {"blogger:read", "blogger:write"}
            if tenant["role"] == CLIENT_PRO and tenant["publish_enabled"]:
                scopes |= (normalize_scopes(requested, legacy_owner=False) & {"blogger:publish"})
        if not scopes:
            return _oauth_error("invalid_scope", "The requested permissions are not available to this client plan.")
        granted_scope = " ".join(sorted(scopes))
    tenant_id = identity.get("tenant_id")
    tenant_claims = tenant_store.tenant_context(tenant_id) if tenant_id else {}
    code = _signed_payload_encode({
        "client_id": record["client_id"], "redirect_uri": record["redirect_uri"],
        "challenge": record["challenge"], "state": record["state"],
        "resource": record["resource"], "scope": granted_scope,
        "role": identity["role"], "tenant_id": tenant_id,
        "allowed_blog_ids": (tenant_claims or {}).get("allowed_blog_ids", []),
        "publish_enabled": (tenant_claims or {}).get("publish_enabled", False),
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
    grant_type = form.get("grant_type", "")
    if grant_type == "refresh_token":
        refresh = _signed_payload_decode(form.get("refresh_token", ""), "oauth-refresh")
        client_id = form.get("client_id", "")
        resource = _oauth_resource(request)
        refresh_scopes = normalize_scopes(refresh.get("scope"), legacy_owner=True) if refresh else set()
        if (
            not refresh
            or not client_id
            or client_id != refresh.get("client_id")
            or refresh.get("resource") != resource
            or not refresh_scopes
        ):
            return _oauth_error("invalid_grant", "The refresh token is invalid, expired, or was issued to another client.")
        requested_resource = form.get("resource")
        if requested_resource and requested_resource != resource:
            return _oauth_error("invalid_target", "The requested resource is not this MCP server.")
        requested_scope = form.get("scope")
        if requested_scope:
            requested_scopes = normalize_scopes(requested_scope, legacy_owner=True)
            if not requested_scopes or not requested_scopes.issubset(refresh_scopes):
                return _oauth_error("invalid_scope", "The requested scope exceeds the original authorization.")
        now = int(time.time())
        role = refresh.get("role", OWNER)
        tenant_id = refresh.get("tenant_id")
        tenant_claims = tenant_store.tenant_context(tenant_id) if role != OWNER and tenant_id else {}
        if role != OWNER and (not tenant_claims or not tenant_claims.get("allowed_blog_ids")):
            return _oauth_error("invalid_grant", "The customer tenant is inactive or has no connected blog.")
        access_token = _jwt_encode({
            "iss": _oauth_base(request), "sub": client_id, "aud": resource,
            "iat": now, "exp": now + _OAUTH_ACCESS_TTL, "jti": secrets.token_urlsafe(16),
            "client_id": client_id, "scope": refresh["scope"], "role": role,
            "tenant_id": tenant_id,
            "allowed_blog_ids": (tenant_claims or {}).get("allowed_blog_ids", []),
            "publish_enabled": (tenant_claims or {}).get("publish_enabled", False),
        })
        return JSONResponse({
            "access_token": access_token,
            "token_type": "Bearer",
            "expires_in": _OAUTH_ACCESS_TTL,
            "refresh_token": form["refresh_token"],
            "scope": refresh["scope"],
        }, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})
    if grant_type != "authorization_code":
        return _oauth_error("unsupported_grant_type", "Supported grants are authorization_code and refresh_token.")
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
    role = record.get("role", OWNER)
    tenant_id = record.get("tenant_id")
    tenant_claims = tenant_store.tenant_context(tenant_id) if role != OWNER and tenant_id else {}
    if role != OWNER and (not tenant_claims or not tenant_claims.get("allowed_blog_ids")):
        return _oauth_error("invalid_grant", "The customer tenant is inactive or has no connected blog.")
    token = _jwt_encode({
        "iss": _oauth_base(request), "sub": record["client_id"], "aud": record["resource"],
        "iat": now, "exp": now + _OAUTH_ACCESS_TTL, "jti": secrets.token_urlsafe(16),
        "client_id": record["client_id"], "scope": record["scope"], "role": role,
        "tenant_id": tenant_id,
        "allowed_blog_ids": (tenant_claims or {}).get("allowed_blog_ids", []),
        "publish_enabled": (tenant_claims or {}).get("publish_enabled", False),
    })
    refresh_token = _signed_payload_encode({
        "client_id": record["client_id"], "resource": record["resource"],
        "scope": record["scope"], "role": role, "tenant_id": tenant_id,
        "iat": now, "exp": now + _OAUTH_REFRESH_TTL, "jti": secrets.token_urlsafe(24),
    }, "oauth-refresh")
    return JSONResponse({
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": _OAUTH_ACCESS_TTL,
        "refresh_token": refresh_token,
        "scope": record["scope"],
    }, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})



# Facebook Page integration. Tokens are read only from Render environment variables.
FB_GRAPH_API_VERSION = os.getenv("FB_GRAPH_API_VERSION", "v23.0").strip()


def _facebook_config() -> tuple[str, str]:
    missing = [key for key in ("FB_PAGE_ID", "FB_PAGE_TOKEN") if not os.getenv(key)]
    if missing:
        raise RuntimeError("Facebook integration is not configured; missing environment variable(s): " + ", ".join(missing))
    return os.environ["FB_PAGE_ID"].strip(), os.environ["FB_PAGE_TOKEN"].strip()


def _facebook_request(method: str, endpoint: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    page_id, token = _facebook_config()
    import requests

    url = f"https://graph.facebook.com/{FB_GRAPH_API_VERSION}/{endpoint.lstrip('/')}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = requests.request(
            method, url, headers=headers, params=(data or {}) if method == "GET" else None, data=(data or {}) if method != "GET" else None, timeout=30
        )
        payload = response.json()
    except requests.RequestException as exc:
        raise RuntimeError(f"Facebook Graph API network error ({type(exc).__name__}).") from None
    except ValueError:
        raise RuntimeError("Facebook Graph API returned a non-JSON response.") from None
    if not response.ok or (isinstance(payload, dict) and payload.get("error")):
        error = payload.get("error", {}) if isinstance(payload, dict) else {}
        code = error.get("code", "unknown")
        subcode = error.get("error_subcode")
        # Never include Graph API messages or request URLs: they may contain secrets.
        raise RuntimeError(f"Facebook Graph API request failed (HTTP {response.status_code}, code {code}, subcode {subcode}).")
    if not isinstance(payload, dict):
        raise RuntimeError("Facebook Graph API returned an unexpected response.")
    return payload


@mcp.tool
def facebook_page_info() -> dict[str, Any]:
    """Return basic information about the configured Facebook Page. The page token is never returned."""
    page_id, _ = _facebook_config()
    result = _facebook_request("GET", page_id, {"fields": "id,name,category,link"})
    return {
        "id": result.get("id"),
        "name": result.get("name"),
        "category": result.get("category"),
        "link": result.get("link"),
    }


@mcp.tool
def facebook_post(message: str, link: str | None = None, image_url: str | None = None) -> dict[str, Any]:
    """Publish a post to the configured Facebook Page, optionally with a link and/or public HTTPS image URL. Returns only the post identifier and permalink when available."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message is required.")
    if link:
        parsed_link = urlsplit(link.strip())
        if parsed_link.scheme not in {"http", "https"} or not parsed_link.netloc or parsed_link.username or parsed_link.password:
            raise ValueError("link must be a valid public HTTP(S) URL.")
    if image_url:
        parsed_image = urlsplit(image_url.strip())
        if parsed_image.scheme != "https" or not parsed_image.netloc or parsed_image.username or parsed_image.password:
            raise ValueError("image_url must be a public HTTPS URL.")
        caption = message.strip()
        if link:
            caption += "\\n\\n" + link.strip()
        result = _facebook_request("POST", f"{_facebook_config()[0]}/photos", {
            "url": image_url.strip(),
            "caption": caption,
            "published": "true",
        })
        post_id = result.get("post_id") or result.get("id")
    else:
        data: dict[str, Any] = {"message": message.strip()}
        if link:
            data["link"] = link.strip()
        result = _facebook_request("POST", f"{_facebook_config()[0]}/feed", data)
        post_id = result.get("id")
    return {"published": True, "post_id": post_id}





# Instagram Graph API integration. The linked Instagram professional account is
# discovered from the configured Facebook Page; IG_USER_ID is never manual.
def _instagram_account() -> dict[str, Any]:
    page_id, _ = _facebook_config()
    result = _facebook_request(
        "GET", page_id,
        {"fields": "instagram_business_account{id,username,name,profile_picture_url}"},
    )
    account = result.get("instagram_business_account")
    if not isinstance(account, dict) or not account.get("id"):
        raise RuntimeError(
            "No Instagram professional account is linked to the configured Facebook Page. "
            "Link an Instagram Business or Creator account to that Page in Meta settings."
        )
    return account


@mcp.tool
def instagram_info() -> dict[str, Any]:
    """Return information about the Instagram professional account linked to the configured Facebook Page. IG_USER_ID is discovered automatically; no Instagram token is returned."""
    account = _instagram_account()
    return {
        "id": account.get("id"),
        "username": account.get("username"),
        "name": account.get("name"),
        "profile_picture_url": account.get("profile_picture_url"),
    }


def _facebook_diagnostic_get(endpoint: str, params: dict[str, Any], token: str) -> dict[str, Any]:
    """Diagnostic-only Graph request. Never returns request URLs or token values."""
    import requests
    url = f"https://graph.facebook.com/{FB_GRAPH_API_VERSION}/{endpoint.lstrip('/')}"
    try:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=30,
        )
        try:
            payload = response.json()
        except ValueError:
            return {"ok": False, "http_status": response.status_code, "error": {"type": "NonJSONResponse"}}
    except requests.RequestException as exc:
        return {"ok": False, "error": {"type": type(exc).__name__}}
    if not response.ok or (isinstance(payload, dict) and payload.get("error")):
        err = payload.get("error", {}) if isinstance(payload, dict) else {}
        return {
            "ok": False,
            "http_status": response.status_code,
            "error": {
                "type": err.get("type"),
                "code": err.get("code"),
                "error_subcode": err.get("error_subcode"),
                "is_transient": err.get("is_transient"),
                "fbtrace_id": err.get("fbtrace_id"),
            },
        }
    return {"ok": True, "data": payload}


@mcp.tool
def instagram_diagnostics() -> dict[str, Any]:
    """Safely diagnose Facebook Page token permissions and both Instagram Page connection fields. Never returns the page token or app secret."""
    page_id, page_token = _facebook_config()
    result: dict[str, Any] = {
        "page_id": page_id,
        "debug_token": None,
        "page_fields": {},
        "notes": [],
    }

    app_id = os.getenv("FB_APP_ID", "").strip()
    app_secret = os.getenv("FB_APP_SECRET", "").strip()
    if app_id and app_secret:
        debug = _facebook_diagnostic_get(
            "debug_token",
            {"input_token": page_token, "access_token": f"{app_id}|{app_secret}"},
            page_token,
        )
        if debug.get("ok") and isinstance(debug.get("data"), dict):
            data = debug["data"].get("data", {})
            result["debug_token"] = {
                "ok": True,
                "is_valid": data.get("is_valid"),
                "app_id": data.get("app_id"),
                "type": data.get("type"),
                "application": data.get("application"),
                "expires_at": data.get("expires_at"),
                "data_access_expires_at": data.get("data_access_expires_at"),
                "scopes": data.get("scopes", []),
                "granular_scopes": data.get("granular_scopes", []),
                "user_id": data.get("user_id"),
                "profile_id": data.get("profile_id"),
            }
        else:
            result["debug_token"] = debug
    else:
        result["debug_token"] = {
            "ok": False,
            "available": False,
            "reason": "FB_APP_ID and FB_APP_SECRET are not configured; Meta debug_token requires an app access token.",
            "required_environment_variables": ["FB_APP_ID", "FB_APP_SECRET"],
        }

    for field in ("instagram_business_account", "connected_instagram_account"):
        response = _facebook_diagnostic_get(
            page_id,
            {"fields": f"{field}{{id,username,name,profile_picture_url}}"},
            page_token,
        )
        if response.get("ok"):
            data = response.get("data", {})
            account = data.get(field) if isinstance(data, dict) else None
            result["page_fields"][field] = {
                "ok": True,
                "present": isinstance(account, dict) and bool(account.get("id")),
                "account": account if isinstance(account, dict) else None,
            }
        else:
            result["page_fields"][field] = response

    result["notes"].append(
        "A missing field with a successful response indicates no account exposed in that connection field; "
        "an error code/subcode indicates a permissions, token, or API-access issue."
    )
    return result


@mcp.tool
def instagram_post(image_url: str, caption: str) -> dict[str, Any]:
    """Publish an Instagram photo post to the professional account linked to the configured Facebook Page. Requires a publicly accessible HTTPS image URL and a caption."""
    if not isinstance(caption, str) or not caption.strip():
        raise ValueError("caption is required.")
    parsed_image = urlsplit(image_url.strip())
    if parsed_image.scheme != "https" or not parsed_image.netloc or parsed_image.username or parsed_image.password:
        raise ValueError("image_url must be a public HTTPS URL.")
    account = _instagram_account()
    account_id = str(account["id"])
    container = _facebook_request("POST", f"{account_id}/media", {
        "image_url": image_url.strip(),
        "caption": caption.strip(),
    })
    creation_id = container.get("id")
    if not creation_id:
        raise RuntimeError("Instagram media container creation returned no identifier.")
    published = _facebook_request("POST", f"{account_id}/media_publish", {
        "creation_id": creation_id,
    })
    media_id = published.get("id")
    if not media_id:
        raise RuntimeError("Instagram publish response returned no media identifier.")
    return {
        "published": True,
        "media_id": media_id,
        "username": account.get("username"),
        "permalink": None,
        "note": "Instagram Graph API publish completed; permalink is not requested in this operation.",
    }


GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"


def _gmail_credentials() -> Credentials:
    creds = _credentials()
    if not creds.token:
        raise RuntimeError("Google OAuth did not return an access token.")
    # Google refresh tokens retain their originally granted scopes. Check the
    # live access token's scope before attempting a send, without exposing it.
    import requests
    response = requests.get(
        "https://oauth2.googleapis.com/tokeninfo",
        params={"access_token": creds.token},
        timeout=20,
    )
    if not response.ok:
        raise RuntimeError("Google token validation failed; reauthorize the Google account.")
    granted = set(response.json().get("scope", "").split())
    if GMAIL_SEND_SCOPE not in granted:
        raise PermissionError(
            "Gmail send permission is not granted. Open /auth/google and approve the updated Google permissions."
        )
    return creds


@mcp.tool
def gmail_api_diagnostics() -> dict[str, Any]:
    """Check Google OAuth refresh and Gmail API send-scope availability over HTTPS. Does not send email or reveal tokens."""
    try:
        creds = _gmail_credentials()
        return {
            "ok": True,
            "provider": "Gmail API",
            "transport": "HTTPS",
            "send_scope_granted": True,
            "test": "Google OAuth token refreshed and Gmail send scope verified; no email was sent.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "provider": "Gmail API",
            "transport": "HTTPS",
            "error_type": type(exc).__name__,
            "message": str(exc)[:300],
            "email_sent": False,
        }


@mcp.tool
def send_email(to: list[str], subject: str, body: str, html_body: str | None = None,
               reply_to: str | None = None) -> dict[str, Any]:
    """Send an email through the official Gmail API over HTTPS. Requires Gmail send permission granted through Google OAuth; no SMTP ports or credentials are used."""
    if not to or not isinstance(to, list):
        raise ValueError("At least one recipient address is required.")
    recipients = [_valid_email(item) for item in to]
    if not isinstance(subject, str) or not subject.strip() or any(ch in subject for ch in "\\r\\n"):
        raise ValueError("A non-empty subject without line breaks is required.")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("A non-empty plain-text body is required.")
    msg = EmailMessage()
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject.strip()
    if reply_to:
        msg["Reply-To"] = _valid_email(reply_to)
    msg.set_content(body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")
    creds = _gmail_credentials()
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
    result = service.users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()
    return {
        "sent": True,
        "provider": "Gmail API",
        "transport": "HTTPS",
        "recipient_count": len(recipients),
        "message_id": result.get("id"),
        "thread_id": result.get("threadId"),
        "message": "Gmail API accepted the message.",
    }


class BearerAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: StarletteRequest, call_next):
        identity_token = None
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
            if claims.get("role") != OWNER:
                tenant = tenant_store.tenant_context(str(claims.get("tenant_id") or ""))
                if not tenant or not tenant.get("allowed_blog_ids"):
                    return JSONResponse({"error": "forbidden", "reason": "Tenant is inactive or has no connected Blogger blog."}, status_code=403)
                claims["role"] = tenant["role"]
                claims["allowed_blog_ids"] = tenant["allowed_blog_ids"]
                claims["publish_enabled"] = tenant["publish_enabled"]
            request.scope["oauth_claims"] = claims
            identity_token = _REQUEST_IDENTITY.set(claims)
            if request.method == "POST":
                raw_body = await request.body()
                try:
                    payload = json.loads(raw_body or b"{}")
                except (TypeError, ValueError):
                    payload = {}
                if isinstance(payload, dict) and payload.get("method") == "tools/call":
                    params = payload.get("params") if isinstance(payload.get("params"), dict) else {}
                    tool_name = str(params.get("name") or "")
                    arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
                    decision = authorize_tool(tool_name, arguments, claims)
                    required_scope = required_scope_for_tool(tool_name, arguments)
                    granted_scopes = set(claims.get("scopes") or [])
                    if not decision.get("allowed") or required_scope not in granted_scopes:
                        _REQUEST_IDENTITY.reset(identity_token)
                        return JSONResponse({
                            "error": "forbidden", "tool": tool_name, "risk": decision.get("risk"),
                            "reason": decision.get("reason", "OAuth scope does not permit this action."),
                            "required_scope": required_scope,
                        }, status_code=403)
                sent = False
                async def replay_body():
                    nonlocal sent
                    if not sent:
                        sent = True
                        return {"type": "http.request", "body": raw_body, "more_body": False}
                    return {"type": "http.request", "body": b"", "more_body": False}
                request._receive = replay_body
        try:
            return await call_next(request)
        finally:
            if identity_token is not None:
                _REQUEST_IDENTITY.reset(identity_token)


def _oauth_flow(state: str | None = None) -> Flow:
    _require_env("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET")
    client_config = {
        "web": {
            "client_id": os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "auth_uri": GOOGLE_AUTH_URI,
            "token_uri": GOOGLE_TOKEN_URI,
            "redirect_uris": [REDIRECT_URI],
        }
    }
    # This is a confidential Google OAuth Web client. Do not request PKCE:
    # the callback creates a new Flow instance and therefore has no verifier
    # from the authorization request. Explicitly disable verifier generation.
    return Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        redirect_uri=REDIRECT_URI,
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
    _require_env("MCP_SECRET")
    state = _sign_state(f"{int(time.time())}:{secrets.token_urlsafe(24)}")
    flow = _oauth_flow()
    url, _ = flow.authorization_url(
        access_type="offline",
        prompt="consent",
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
            # Reuse the exact registered callback URI and requested scope set
            # from the authorization request.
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


@asynccontextmanager
async def lifespan(app):
    async with _mcp_app.lifespan(app):
        worker = AgrentingWorker()
        worker.start()
        try:
            yield
        finally:
            worker.stop()


app = Starlette(lifespan=lifespan, routes=[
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
