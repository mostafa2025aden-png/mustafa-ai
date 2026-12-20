"""Narrow, authenticated API bridge for ChatGPT to manage the configured Blogger blog."""
import hmac
import os
import threading
import time
from collections import defaultdict, deque

from flask import Blueprint, jsonify, request

WINDOW_SECONDS = 60
MAX_REQUESTS_PER_WINDOW = 30
_requests = defaultdict(deque)
_lock = threading.Lock()


def _authorized():
    expected = (os.environ.get("CHATGPT_BLOGGER_API_KEY") or "").strip()
    supplied = (request.headers.get("Authorization") or "").strip()
    if not expected or not supplied.startswith("Bearer "):
        return False, "bridge_not_configured" if not expected else "unauthorized"
    token = supplied[7:].strip()
    if not token or not hmac.compare_digest(token, expected):
        return False, "unauthorized"
    now = time.monotonic()
    key = request.remote_addr or "unknown"
    with _lock:
        bucket = _requests[key]
        while bucket and now - bucket[0] > WINDOW_SECONDS:
            bucket.popleft()
        if len(bucket) >= MAX_REQUESTS_PER_WINDOW:
            return False, "rate_limited"
        bucket.append(now)
    return True, ""


def register_chatgpt_bridge(app, blogger_manager, blogger_audit, gsc_inspector):
    bp = Blueprint("chatgpt_blogger_bridge", __name__)

    @bp.before_request
    def protect_bridge():
        ok, reason = _authorized()
        if not ok:
            if reason == "bridge_not_configured":
                return jsonify({"ok": False, "error": "API bridge key is not configured on the server."}), 503
            if reason == "rate_limited":
                return jsonify({"ok": False, "error": "Rate limit exceeded. Retry shortly."}), 429
            return jsonify({"ok": False, "error": "Unauthorized."}), 401

    @bp.get("/api/chatgpt/v1/status")
    def status():
        return jsonify({
            "ok": True,
            "service": "mustafa-ai-blogger-bridge",
            "blogger_configured": bool(
                (os.environ.get("BLOGGER_CLIENT_ID") or "").strip()
                and (os.environ.get("BLOGGER_CLIENT_SECRET") or "").strip()
                and (os.environ.get("BLOGGER_REFRESH_TOKEN") or "").strip()
                and (os.environ.get("BLOG_ID") or "").strip()
            ),
            "supported_actions": ["list", "get", "publish", "update", "audit", "analytics"],
        })

    @bp.post("/api/chatgpt/v1/blogger")
    def blogger_action():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"ok": False, "error": "A JSON object is required."}), 400

        action = str(data.get("action") or "").strip().lower()
        if action not in {"list", "get", "publish", "update", "audit", "analytics"}:
            return jsonify({"ok": False, "error": "Unsupported action."}), 400

        try:
            if action == "audit":
                result = blogger_audit()
            elif action == "analytics":
                result = gsc_inspector("analytics", "")
            elif action == "list":
                result = blogger_manager("list")
            elif action == "get":
                post_id = str(data.get("post_id") or "").strip()
                if not post_id:
                    return jsonify({"ok": False, "error": "post_id is required for get."}), 400
                result = blogger_manager("get", post_id=post_id)
            elif action == "publish":
                title = str(data.get("title") or "").strip()
                content = str(data.get("content") or "").strip()
                labels = str(data.get("labels") or "").strip()
                if not title or not content:
                    return jsonify({"ok": False, "error": "title and content are required for publish."}), 400
                result = blogger_manager("post", title=title, content=content, labels=labels)
            else:  # update
                post_id = str(data.get("post_id") or "").strip()
                if not post_id:
                    return jsonify({"ok": False, "error": "post_id is required for update."}), 400
                title = str(data.get("title") or "").strip()
                content = str(data.get("content") or "").strip()
                labels = str(data.get("labels") or "").strip()
                if not any((title, content, labels)):
                    return jsonify({"ok": False, "error": "Provide at least one field to update."}), 400
                result = blogger_manager("update", title=title, content=content, labels=labels, post_id=post_id)

            result_text = str(result or "").strip()
            failed_markers = ("فشل ", "خطأ:", "تعذر ", "غير معروف", "لا يمكن")
            success = bool(result_text) and not result_text.startswith(failed_markers)
            return jsonify({"ok": success, "action": action, "result": result_text[:30000]}), (200 if success else 502)
        except Exception as exc:
            # Never return request headers, credentials, or exception payloads to the caller.
            app.logger.exception("ChatGPT Blogger bridge action failed: %s", action)
            return jsonify({"ok": False, "error": "The requested Blogger operation failed."}), 500

    app.register_blueprint(bp)
