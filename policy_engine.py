"""Server-side role and tool policy enforcement for Mustafa AI.
Fail-closed: unknown tools and client requests without a trusted tenant/blog binding are denied.
"""
from __future__ import annotations
from typing import Any

OWNER = "OWNER"
CLIENT_PRO = "CLIENT_PRO"
CLIENT_BASIC = "CLIENT_BASIC"
MARKETPLACE = "MARKETPLACE"
ROLES = {OWNER, CLIENT_PRO, CLIENT_BASIC, MARKETPLACE}
READ, WRITE, PUBLISH, DESTRUCTIVE = "READ", "WRITE", "PUBLISH", "DESTRUCTIVE"
RISKS = {READ, WRITE, PUBLISH, DESTRUCTIVE}

OAUTH_SCOPES = {"blogger:read", "blogger:write", "blogger:publish", "admin:system"}
OWNER_SCOPES = set(OAUTH_SCOPES)
SCOPE_BY_RISK = {READ: "blogger:read", WRITE: "blogger:write", PUBLISH: "blogger:publish", DESTRUCTIVE: "admin:system"}

OWNER_ONLY_TOOLS = {
    "manage_render", "control_phone", "edit_project_file", "read_project_file",
    "run_python_code", "mcp_call_tool", "mcp_discover_tools", "mcp_list_tools",
    "mcp_registry_search", "manage_facebook", "manage_google_workspace",
    "facebook_page_info", "facebook_post", "instagram_info",
    "instagram_diagnostics", "instagram_post", "send_email",
    "gmail_api_diagnostics", "api_request", "list_blogs", "request_indexing",
}
BLOG_SCOPED_TOOLS = {
    "list_posts", "search_posts", "get_post", "create_draft", "publish_post",
    "update_post", "delete_post", "schedule_post", "upload_image",
    "revert_to_draft", "list_pages", "create_page", "update_page", "delete_page",
    "list_comments", "approve_comment", "delete_comment", "mark_spam",
    "get_stats", "get_blog_settings", "list_labels", "duplicate_post",
    "export_posts", "find_internal_links", "seo_audit", "submit_sitemap",
}
CLIENT_FORBIDDEN_BLOG_TOOLS = {
    "delete_post", "revert_to_draft", "delete_page", "delete_comment", "mark_spam",
}
CLIENT_TOOL_ALLOWLIST = {
    "search_web", "open_url", "generate_image", "save_memory_fact",
    *(BLOG_SCOPED_TOOLS - CLIENT_FORBIDDEN_BLOG_TOOLS),
}
TOOL_RISKS = {
    "search_web": READ, "open_url": READ, "inspect_seo": READ,
    "manage_blogger": READ, "manage_facebook": READ, "manage_google_workspace": READ,
    "read_project_file": READ, "edit_project_file": DESTRUCTIVE,
    "manage_render": DESTRUCTIVE, "control_phone": DESTRUCTIVE,
    "run_python_code": DESTRUCTIVE, "mcp_call_tool": DESTRUCTIVE,
    "mcp_discover_tools": READ, "mcp_registry_search": READ, "mcp_list_tools": READ,
    "generate_image": WRITE, "generate_video": WRITE, "save_memory_fact": WRITE,
    "list_blogs": READ, "list_posts": READ, "search_posts": READ, "get_post": READ,
    "list_pages": READ, "list_comments": READ, "list_labels": READ, "export_posts": READ,
    "find_internal_links": READ, "seo_audit": READ, "get_blog_settings": READ,
    "get_stats": READ, "request_indexing": READ, "upload_image": WRITE,
    "create_draft": WRITE, "update_post": WRITE, "create_page": WRITE,
    "update_page": WRITE, "duplicate_post": WRITE, "submit_sitemap": WRITE,
    "publish_post": PUBLISH, "schedule_post": PUBLISH, "facebook_post": PUBLISH,
    "instagram_post": PUBLISH, "send_email": PUBLISH,
    "delete_post": DESTRUCTIVE, "revert_to_draft": DESTRUCTIVE,
    "delete_page": DESTRUCTIVE, "delete_comment": DESTRUCTIVE,
    "mark_spam": DESTRUCTIVE, "approve_comment": WRITE,
    "facebook_page_info": READ, "instagram_info": READ,
    "instagram_diagnostics": READ, "gmail_api_diagnostics": READ,
    "api_request": DESTRUCTIVE,
}

def normalize_scopes(scope: Any, legacy_owner: bool = False) -> set[str]:
    if isinstance(scope, (list, tuple, set)):
        values = {str(x).strip() for x in scope if str(x).strip()}
    else:
        values = {x for x in str(scope or "").split() if x}
    if legacy_owner and values == {"blogger"}:
        return set(OWNER_SCOPES)
    return values if values and values.issubset(OAUTH_SCOPES) else set()

def _role(identity: dict[str, Any]) -> str:
    value = str(identity.get("role") or "").strip().upper()
    return value if value in ROLES else ""

def classify_tool(tool_name: str, arguments: dict[str, Any] | None = None) -> str:
    args = arguments if isinstance(arguments, dict) else {}
    name = str(tool_name or "").strip()
    if name == "manage_blogger":
        return {"list": READ, "get": READ, "update": WRITE, "post": PUBLISH,
                "publish": PUBLISH, "delete": DESTRUCTIVE}.get(str(args.get("action") or "list").lower(), DESTRUCTIVE)
    if name == "inspect_seo":
        return WRITE if str(args.get("action") or "analytics").lower() in {"sitemap", "submit_sitemap"} else READ
    if name == "manage_facebook":
        return {"list": READ, "comments": READ, "post": PUBLISH,
                "delete": DESTRUCTIVE}.get(str(args.get("action") or "list").lower(), DESTRUCTIVE)
    if name == "manage_google_workspace":
        action = str(args.get("action") or "gmail_list").lower()
        if action == "gmail_send": return PUBLISH
        if action in {"gmail_draft", "drive_create_doc", "drive_create_file"}: return WRITE
        if action in {"gmail_list", "gmail_read", "drive_list", "drive_read"}: return READ
        return DESTRUCTIVE
    if name == "api_request":
        return READ if str(args.get("method") or "").upper() == "GET" else DESTRUCTIVE
    return TOOL_RISKS.get(name, DESTRUCTIVE)

def required_scope_for_tool(tool_name: str, arguments: dict[str, Any] | None = None) -> str:
    return SCOPE_BY_RISK[classify_tool(tool_name, arguments)]

def _tenant_blog_allowed(name: str, args: dict[str, Any], identity: dict[str, Any]) -> bool:
    tenant_id = str(identity.get("tenant_id") or "").strip()
    allowed = identity.get("allowed_blog_ids")
    if not tenant_id or not isinstance(allowed, (list, tuple, set)) or not allowed:
        return False
    allowed_ids = {str(x).strip() for x in allowed if str(x).strip()}
    if name == "api_request":
        import re
        match = re.search(r"/blogs/([0-9]+)(?:/|$)", str(args.get("path") or ""))
        return bool(match and match.group(1) in allowed_ids)
    if name == "manage_blogger":
        # This legacy wrapper targets a process-wide BLOG_ID, so clients cannot use it.
        return False
    blog_id = str(args.get("blog_id") or "").strip()
    # A single-blog tenant has an unambiguous server-side default. Multi-blog
    # tenants must specify a blog_id so the request cannot choose implicitly.
    if not blog_id:
        return len(allowed_ids) == 1
    return blog_id in allowed_ids

def authorize_tool(tool_name: str, arguments: dict[str, Any] | None, identity: dict[str, Any] | None,
                   resource_tenant_id: str | None = None) -> dict[str, Any]:
    args = arguments if isinstance(arguments, dict) else {}
    actor = identity if isinstance(identity, dict) else {}
    role = _role(actor)
    risk = classify_tool(tool_name, args)
    if not role:
        return {"allowed": False, "risk": risk, "reason": "Missing or invalid authenticated role."}
    if role == OWNER:
        return {"allowed": True, "risk": risk, "reason": "Owner role authorized."}
    if role == MARKETPLACE:
        if tool_name not in {"search_web", "open_url"}:
            return {"allowed": False, "risk": risk, "reason": "Marketplace agents are restricted to public web research tools."}
        if not str(actor.get("tenant_id") or "").strip():
            return {"allowed": False, "risk": risk, "reason": "A marketplace execution identity is required."}
        return {"allowed": True, "risk": risk, "reason": "Marketplace public-research tool authorized."}
    if tool_name in OWNER_ONLY_TOOLS or tool_name not in CLIENT_TOOL_ALLOWLIST:
        return {"allowed": False, "risk": risk, "reason": "This tool is not enabled for client tenants."}
    if risk == DESTRUCTIVE:
        return {"allowed": False, "risk": risk, "reason": "Destructive actions are owner-only."}
    tenant_id = str(actor.get("tenant_id") or "").strip()
    if not tenant_id:
        return {"allowed": False, "risk": risk, "reason": "A trusted tenant identity is required."}
    if resource_tenant_id is not None and str(resource_tenant_id) != tenant_id:
        return {"allowed": False, "risk": risk, "reason": "Cross-tenant access is forbidden."}
    if tool_name in BLOG_SCOPED_TOOLS and not _tenant_blog_allowed(tool_name, args, actor):
        return {"allowed": False, "risk": risk, "reason": "The requested blog is not assigned to this tenant."}
    if risk == PUBLISH:
        if not (role == CLIENT_PRO and bool(actor.get("publish_enabled"))) and not bool(actor.get("publish_approved")):
            return {"allowed": False, "risk": risk, "reason": "Publishing requires an enabled plan or server-issued approval."}
    return {"allowed": True, "risk": risk, "reason": "Tenant policy authorized."}

def allowed_tools_for_role(role: str) -> set[str]:
    role = str(role or "").upper()
    if role == OWNER: return set(TOOL_RISKS)
    if role == MARKETPLACE: return {"search_web", "open_url"}
    if role in {CLIENT_PRO, CLIENT_BASIC}: return set(CLIENT_TOOL_ALLOWLIST)
    return set()
