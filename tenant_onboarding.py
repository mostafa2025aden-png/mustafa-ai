"""Separate customer signup/login and per-tenant Google Blogger OAuth."""
from __future__ import annotations

import hmac
import os
import secrets
from urllib.parse import urlencode

import requests
from flask import Blueprint, abort, redirect, render_template_string, request, session, url_for

import tenant_store

bp = Blueprint("tenant_onboarding", __name__)
GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
BLOGGER_BLOGS = "https://www.googleapis.com/blogger/v3/users/self/blogs"


def _page(title, body):
    return render_template_string("""<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{title}}</title><style>
body{margin:0;background:#080d18;color:#e5edf8;font:16px system-ui;display:grid;place-items:center;min-height:100vh}
main{width:min(92vw,460px);background:#111c2d;border:1px solid #26364d;border-radius:18px;padding:24px;box-sizing:border-box}
h2{margin-top:0}input,button{box-sizing:border-box;width:100%;padding:13px;margin:8px 0;border-radius:9px;border:1px solid #3a4c66;background:#091322;color:#fff}
button{background:#087fc2;border:0;font-weight:700}a{color:#66c4ff}.muted{color:#9aabc2;font-size:13px}.error{color:#ff8c8c}
</style><main><h2>{{title}}</h2>{{body|safe}}</main></html>""", title=title, body=body)


def _csrf():
    if "_tenant_csrf" not in session:
        session["_tenant_csrf"] = secrets.token_urlsafe(24)
    return session["_tenant_csrf"]


def _check_csrf():
    supplied = request.form.get("csrf", "")
    expected = session.get("_tenant_csrf", "")
    if not expected or not hmac.compare_digest(supplied, expected):
        abort(400, "Invalid form session.")


def _tenant_required():
    tenant_id = session.get("client_tenant_id")
    user_id = session.get("client_user_id")
    if not tenant_id or not user_id or session.get("is_owner"):
        abort(401)
    context = tenant_store.tenant_context(tenant_id)
    if not context:
        session.clear()
        abort(401)
    return tenant_id, user_id


def _google_config():
    # Prefer tenant-specific GOOGLE_* names; fall back to the existing Blogger OAuth
    # credentials so deployments do not need to duplicate secret values in Render.
    client_id = (os.getenv("GOOGLE_CLIENT_ID") or os.getenv("BLOGGER_CLIENT_ID") or "").strip()
    client_secret = (os.getenv("GOOGLE_CLIENT_SECRET") or os.getenv("BLOGGER_CLIENT_SECRET") or "").strip()
    redirect_uri = os.getenv("TENANT_GOOGLE_REDIRECT_URI", "").strip()
    if not redirect_uri:
        redirect_uri = request.url_root.rstrip("/") + url_for("tenant_onboarding.google_callback")
    if not client_id or not client_secret:
        raise RuntimeError("Google OAuth client is not configured.")
    if not redirect_uri.startswith("https://") and not redirect_uri.startswith("http://localhost"):
        raise RuntimeError("Tenant Google OAuth callback must use HTTPS.")
    return client_id, client_secret, redirect_uri


@bp.get("/client")
def home():
    if not session.get("client_tenant_id"):
        return redirect(url_for("tenant_onboarding.login"))
    tenant_id, _ = _tenant_required()
    blogs = tenant_store.list_tenant_blogs(tenant_id)
    items = "".join(f"<li>{b['blog_name']} — {b['blog_url']}</li>" for b in blogs)
    body = (f"<p>معرّف مساحة العميل: <code>{tenant_id}</code></p>"
            f"<p>المدونات المرتبطة:</p><ul>{items or '<li>لم تربط مدونة بعد.</li>'}</ul>"
            f"<p><a href='{url_for('tenant_onboarding.google_connect')}'>ربط حساب Google / Blogger</a></p>"
            f"<form method='post' action='{url_for('tenant_onboarding.logout')}'><input type='hidden' name='csrf' value='{_csrf()}'><button>تسجيل الخروج</button></form>")
    return _page("مساحة العميل", body)


@bp.route("/client/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        csrf = _csrf()
        body = f"""<form method="post"><input type="hidden" name="csrf" value="{csrf}">
<input name="tenant_name" placeholder="اسم النشاط أو المدونة" required maxlength="100">
<input name="email" type="email" placeholder="البريد الإلكتروني" required>
<input name="password" type="password" placeholder="كلمة المرور (12 حرفاً على الأقل)" minlength="12" required>
<button>إنشاء حساب عميل</button></form><p class="muted">هذا حساب عميل مستقل ولا يمنح صلاحيات المالك.</p>
<a href="{url_for('tenant_onboarding.login')}">لديك حساب؟ تسجيل الدخول</a>"""
        return _page("إنشاء حساب عميل", body)
    _check_csrf()
    try:
        account = tenant_store.create_account(request.form.get("email"), request.form.get("password"),
                                              request.form.get("tenant_name"))
    except ValueError as exc:
        return _page("تعذر إنشاء الحساب", f"<p class='error'>{str(exc)}</p><a href='{url_for('tenant_onboarding.register')}'>رجوع</a>"), 400
    except Exception:
        return _page("تعذر إنشاء الحساب", "<p class='error'>قد يكون البريد مسجلاً مسبقاً. تحقق وحاول مجدداً.</p>"), 409
    session.clear()
    session.permanent = True
    session["client_user_id"] = account["user_id"]
    session["client_tenant_id"] = account["tenant_id"]
    session["client_role"] = "CLIENT_BASIC"
    return redirect(url_for("tenant_onboarding.home"))


@bp.route("/client/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        csrf = _csrf()
        body = f"""<form method="post"><input type="hidden" name="csrf" value="{csrf}">
<input name="email" type="email" placeholder="البريد الإلكتروني" required>
<input name="password" type="password" placeholder="كلمة المرور" required>
<button>دخول العميل</button></form><a href="{url_for('tenant_onboarding.register')}">إنشاء حساب جديد</a>"""
        return _page("دخول العملاء", body)
    _check_csrf()
    account = tenant_store.authenticate(request.form.get("email"), request.form.get("password"))
    if not account:
        return _page("تعذر تسجيل الدخول", "<p class='error'>بيانات الدخول غير صحيحة أو الحساب غير نشط.</p>"), 401
    session.clear()
    session.permanent = True
    session["client_user_id"] = account["user_id"]
    session["client_tenant_id"] = account["tenant_id"]
    session["client_role"] = account["role"]
    return redirect(url_for("tenant_onboarding.home"))


@bp.post("/client/logout")
def logout():
    _check_csrf()
    session.clear()
    return redirect(url_for("tenant_onboarding.login"))


@bp.get("/client/google/connect")
def google_connect():
    tenant_id, _ = _tenant_required()
    client_id, _, redirect_uri = _google_config()
    state = secrets.token_urlsafe(32)
    session["tenant_google_state"] = state
    session["tenant_google_redirect"] = redirect_uri
    params = {
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": "openid email https://www.googleapis.com/auth/blogger",
        "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true",
        "state": state,
    }
    return redirect(GOOGLE_AUTH + "?" + urlencode(params))


@bp.get("/client/google/callback")
def google_callback():
    tenant_id, user_id = _tenant_required()
    state = request.args.get("state", "")
    expected = session.pop("tenant_google_state", "")
    if not expected or not hmac.compare_digest(state, expected):
        abort(400, "Google OAuth state is invalid or expired.")
    if request.args.get("error"):
        return _page("لم يكتمل الربط", "<p class='error'>لم تمنح Google الإذن المطلوب.</p>"), 400
    code = request.args.get("code", "")
    if not code:
        abort(400)
    client_id, client_secret, redirect_uri = _google_config()
    token_response = requests.post(GOOGLE_TOKEN, data={
        "code": code, "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": redirect_uri, "grant_type": "authorization_code",
    }, timeout=25)
    if not token_response.ok:
        return _page("فشل ربط Google", "<p class='error'>تعذر إكمال تفويض Google. أعد المحاولة.</p>"), 400
    token_data = token_response.json()
    refresh_token = token_data.get("refresh_token")
    access_token = token_data.get("access_token")
    if not refresh_token or not access_token:
        return _page("يلزم تجديد الموافقة", "<p class='error'>Google لم يُرجع Refresh Token. أزل صلاحية التطبيق من حساب Google ثم أعد الربط مع الموافقة.</p>"), 400
    profile = requests.get("https://openidconnect.googleapis.com/v1/userinfo",
                           headers={"Authorization": "Bearer " + access_token}, timeout=20)
    subject = profile.json().get("sub") if profile.ok else None
    blogs_response = requests.get(BLOGGER_BLOGS, headers={"Authorization": "Bearer " + access_token}, timeout=25)
    if not blogs_response.ok:
        return _page("تعذر قراءة المدونات", "<p class='error'>تم التفويض لكن تعذر جلب قائمة Blogger.</p>"), 400
    blogs = blogs_response.json().get("items", [])
    if not blogs:
        return _page("لا توجد مدونات", "<p>حساب Google هذا لا يملك مدونات Blogger متاحة.</p>"), 400
    tenant_store.save_google_token(tenant_id, refresh_token, token_data.get("scope", "").split(), subject)
    session["tenant_google_blogs"] = [
        {"id": str(b.get("id")), "name": str(b.get("name") or "Blogger"),
         "url": str(b.get("url") or "")} for b in blogs if b.get("id")
    ]
    session["tenant_google_subject"] = subject
    return redirect(url_for("tenant_onboarding.google_select"))


@bp.route("/client/google/select", methods=["GET", "POST"])
def google_select():
    tenant_id, user_id = _tenant_required()
    blogs = session.get("tenant_google_blogs") or []
    if not blogs:
        return redirect(url_for("tenant_onboarding.google_connect"))
    if request.method == "GET":
        options = "".join(f"<option value='{b['id']}'>{b['name']}</option>" for b in blogs)
        body = f"""<form method="post"><input type="hidden" name="csrf" value="{_csrf()}">
<select name="blog_id" required>{options}</select><button>تأكيد ربط المدونة</button></form>"""
        return _page("اختر مدونتك", body)
    _check_csrf()
    selected_id = request.form.get("blog_id", "")
    selected = next((b for b in blogs if b["id"] == selected_id), None)
    if not selected:
        abort(400)
    refresh = tenant_store.get_tenant_refresh_token(tenant_id)
    tenant_store.save_google_connection(tenant_id, refresh, [], blogs, selected_id,
                                        session.get("tenant_google_subject"))
    tenant_store.write_audit(tenant_id, user_id, "blog.connected", "blog", selected_id)
    session.pop("tenant_google_blogs", None)
    session.pop("tenant_google_subject", None)
    return redirect(url_for("tenant_onboarding.home"))


def register_tenant_routes(app):
    tenant_store.init_tenant_schema()
    app.register_blueprint(bp)
