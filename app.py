import os, re, json, base64, random, string, threading, requests, datetime, traceback, secrets, time, hashlib, xml.etree.ElementTree as ET
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from blogger_seo_tool import make_permalink, make_search_description, save_metadata
from gemini_keys import get_gemini_api_keys
from task_store import create_task, get_task, update_task
from integration_status import integration_credential_status
from blogger_audit import confirmed_blogger_action
from tools import read_pdf, read_url, web_search, run_python, make_tts, make_image, make_video, blogger_manager, blogger_audit, gsc_inspector, render_manager, phone_bridge, facebook_manager, google_bridge

try:
    from ui import HTML_UI
except Exception:
    HTML_UI = "<!DOCTYPE html><html dir='rtl'><body style='background:#0f172a;color:#fff;font-family:sans-serif;padding:20px'><h2>Mustafa AI</h2><p>حدث خطأ بسيط في واجهة ui.py، أصلحه الآن من الدردشة.</p></body></html>"

app = Flask(__name__)
from chatgpt_bridge import register_chatgpt_bridge

app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=(os.environ.get("COOKIE_SECURE", "true").lower() not in ("0", "false", "no")),
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=int(os.environ.get("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024))),
)
app.permanent_session_lifetime = datetime.timedelta(days=30)
from tenant_onboarding import register_tenant_routes
register_tenant_routes(app)
register_chatgpt_bridge(app, blogger_manager, blogger_audit, gsc_inspector)
_LOGIN_ATTEMPTS = {}
_LOGIN_LOCK = threading.Lock()
_LOGIN_WINDOW_SECONDS = 900
_LOGIN_MAX_ATTEMPTS = 5

@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if request.path == "/visitor":
        response.headers.pop("X-Frame-Options", None)
        response.headers["Content-Security-Policy"] = "frame-ancestors 'self' https://mustafa-guides.blogspot.com https://www.mustafa-guides.blogspot.com"
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

LOCK_HTML = """<!DOCTYPE html><html dir="rtl" lang="ar"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mustafa AI - دخول المالك</title><style>body{margin:0;background:#090d16;color:#f1f5f9;font-family:system-ui,sans-serif;display:flex;align-items:center;justify-content:center;height:100dvh}.box{background:#0e1626;border:1px solid #1e293b;padding:24px;border-radius:16px;width:90%;max-width:360px;text-align:center}input{width:100%;padding:12px;margin:14px 0;border-radius:10px;border:1px solid #334155;background:#090d16;color:#fff;font-size:15px;box-sizing:border-box}button{width:100%;padding:12px;border:none;border-radius:10px;background:#0284c7;color:#fff;font-weight:bold;font-size:15px;cursor:pointer}#err{color:#f87171;font-size:13px;margin-top:10px}</style></head><body><div class="box"><h2>🔐 Mustafa AI</h2><p style="color:#94a3b8;font-size:13px">أدخل كلمة مرور المالك للدخول</p><input id="p" type="password" placeholder="كلمة المرور"><button onclick="go()">دخول</button><div id="err"></div></div><script>async function go(){const r=await fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:document.getElementById('p').value})});if(r.ok)location.reload();else document.getElementById('err').innerText='كلمة المرور غير صحيحة';}</script></body></html>"""
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OWNER_PASSWORD = os.environ.get("OWNER_PASSWORD", "").strip()
REPO_NAME = "mostafa2025aden-png/mustafa-ai"


def get_yemen_dt():
    return datetime.datetime.utcnow() + datetime.timedelta(hours=3)


def get_yemen_time_prefix():
    yemen_now = get_yemen_dt()
    days_ar = {
        "Monday": "الإثنين", "Tuesday": "الثلاثاء", "Wednesday": "الأربعاء",
        "Thursday": "الخميس", "Friday": "الجمعة", "Saturday": "السبت", "Sunday": "الأحد"
    }
    day_name = days_ar.get(yemen_now.strftime("%A"), yemen_now.strftime("%A"))
    return f"[الوقت والتاريخ الحالي في اليمن (UTC+3): {yemen_now.strftime('%Y-%m-%d %I:%M %p')} | {day_name}]\n"


def send_notify(msg):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if token and chat_id:
        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            requests.post(url, json={"chat_id": chat_id, "text": msg, "parse_mode": "HTML"}, timeout=10)
        except Exception as e:
            print(f"Telegram notify error: {e}")


def github_self_edit(filename, new_content="", commit_msg="AI Self-Upgrade", old_text="", new_text="", allow_delete=False):
    if not GITHUB_TOKEN:
        return "مفتاح GITHUB_TOKEN غير مضاف في Render."

    from urllib.parse import quote

    branch = (os.environ.get("MUSTAFA_AI_EDIT_BRANCH") or "mustafa-ai/self-upgrade").strip()
    if not branch or branch.lower() in {"main", "master"}:
        return "تم رفض التعديل: تعديلات الوكيل يجب أن تكون على فرع مستقل وليس على الفرع الرئيسي."
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,180}", branch) or ".." in branch or branch.endswith("/"):
        return "تم رفض التعديل: اسم فرع التحديث غير صالح."

    safe_name = os.path.basename((filename or "").strip())
    if not safe_name:
        return "تم رفض الحفظ: اسم الملف غير صالح."

    host = ".".join(["api", "github", "com"])
    repo_url = f"https://{host}/repos/{REPO_NAME}"
    h = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    branch_url = f"{repo_url}/branches/{quote(branch, safe='')}"
    branch_res = requests.get(branch_url, headers=h, timeout=20)

    if branch_res.status_code == 404:
        main_res = requests.get(f"{repo_url}/branches/main", headers=h, timeout=20)
        if main_res.status_code != 200:
            return f"تعذر قراءة main لإنشاء فرع التحديث ({main_res.status_code})."
        main_sha = (main_res.json().get("commit") or {}).get("sha")
        if not main_sha:
            return "تعذر تحديد commit الفرع الرئيسي لإنشاء فرع التحديث."
        create_res = requests.post(
            f"{repo_url}/git/refs",
            headers=h,
            json={"ref": f"refs/heads/{branch}", "sha": main_sha},
            timeout=20,
        )
        if create_res.status_code not in (200, 201, 422):
            return f"تعذر إنشاء فرع التحديث ({create_res.status_code}): {create_res.text[:180]}"
        branch_res = requests.get(branch_url, headers=h, timeout=20)

    if branch_res.status_code != 200:
        return f"تعذر التحقق من فرع التحديث ({branch_res.status_code})."

    u = f"{repo_url}/contents/{quote(safe_name, safe='')}"
    r = requests.get(u, headers=h, params={"ref": branch}, timeout=20)
    if r.status_code not in (200, 404):
        return f"تعذر قراءة {safe_name} من فرع التحديث ({r.status_code})."
    file_data = r.json() if r.status_code == 200 else {}
    current_code = base64.b64decode(file_data["content"]).decode("utf-8", errors="ignore") if file_data.get("content") else ""

    if old_text:
        if not current_code or old_text not in current_code:
            return f"تم رفض الحفظ: النص المراد استبداله غير مطابق في {safe_name}، اقرأ الملف أولاً."
        if current_code.count(old_text) > 1:
            return f"تم رفض الحفظ لحماية {safe_name}: النص old_text مكرر أكثر من مرة، أرسل سياقاً أطول حتى يكون فريداً."
        final_code = current_code.replace(old_text, new_text, 1)
        if not allow_delete and len(final_code) < len(current_code):
            return f"تم رفض الحفظ لحماية {safe_name}: التعديل يقلّص حجم الملف ({len(current_code)} -> {len(final_code)} حرف). الحذف ممنوع بدون موافقة."
    else:
        if current_code:
            return f"تم رفض الحفظ لحماية {safe_name}: ممنوع استبدال ملف موجود بالكامل. استخدم old_text و new_text للتعديل الجزئي الآمن."
        if not new_content or not new_content.strip():
            return f"تم رفض الحفظ: المحتوى الجديد لملف {safe_name} فارغ."
        final_code = new_content

    if safe_name == "ui.py":
        if not final_code.startswith('HTML_UI = r"""') or not final_code.strip().endswith('</html>"""') or len(final_code) < 4000:
            return "تم رفض الحفظ لحماية الواجهة من التلف"

    if safe_name == "app.py":
        required_markers = ["app = Flask(", "def run_agent(", "@app.route(\"/chat\"", "def github_self_edit(", "/phone/poll", "/telegram_webhook"]
        missing = [m for m in required_markers if m not in final_code]
        if missing or len(final_code) < 4000:
            return f"تم رفض الحفظ لحماية app.py من التلف (عناصر أساسية مفقودة: {missing}). استخدم old_text/new_text."

    if safe_name == "tools.py":
        required_tools = ["def read_pdf(", "def read_url(", "def web_search(", "def blogger_manager(", "def gsc_inspector(", "def make_image("]
        missing = [m for m in required_tools if m not in final_code]
        if missing:
            return f"تم رفض الحفظ لحماية tools.py من فقدان الدوال الأساسية: {missing}"

    if safe_name == "pro_seo.py":
        if "def pro_publish_article(" not in final_code:
            return "تم رفض الحفظ لحماية pro_seo.py: الدالة الأساسية pro_publish_article مفقودة."

    if safe_name == "agent_adk.py":
        required_adk = ["import netrc", "ALL_ADK_TOOLS", "def run_adk_chat(", "def chat_with_fallback("]
        missing = [m for m in required_adk if m not in final_code]
        if missing:
            return f"تم رفض الحفظ لحماية agent_adk.py من فقدان عناصر أساسية: {missing}"

    if safe_name == "mcp_client.py":
        required_mcp = ["def mcp_list_tools(", "def mcp_call_tool(", "def mcp_registry_search(", "def mcp_tools_test("]
        missing = [m for m in required_mcp if m not in final_code]
        if missing:
            return f"تم رفض الحفظ لحماية mcp_client.py من فقدان دوال أساسية: {missing}"

    if safe_name.endswith(".py"):
        try:
            compile(final_code, safe_name, "exec")
        except Exception as e:
            return f"تم رفض الحفظ لوجود خطأ برمجي (Syntax Error): {e}"

    backup_note = ""
    if current_code and file_data.get("sha"):
        ts = get_yemen_dt().strftime("%Y%m%d_%H%M%S")
        backup_path = f"backups/{safe_name}_{ts}.bak"
        backup_url = f"{repo_url}/contents/{backup_path}"
        backup_payload = {
            "message": f"Backup before AI edit: {safe_name}",
            "content": base64.b64encode(current_code.encode("utf-8")).decode(),
            "branch": branch,
        }
        try:
            b_res = requests.put(backup_url, headers=h, json=backup_payload, timeout=20)
            if b_res.status_code not in (200, 201):
                return f"تم رفض الحفظ: فشل إنشاء النسخة الاحتياطية في {backup_path} ({b_res.status_code})."
            backup_note = f" (نسخة احتياطية: {backup_path})"
        except Exception as e:
            return f"تم رفض الحفظ: تعذر إنشاء النسخة الاحتياطية قبل التعديل: {e}"

    payload = {
        "message": commit_msg,
        "content": base64.b64encode(final_code.encode("utf-8")).decode(),
        "branch": branch,
    }
    if file_data.get("sha"):
        payload["sha"] = file_data["sha"]
    res = requests.put(u, headers=h, json=payload, timeout=25)
    if res.status_code not in (200, 201):
        return f"فشل حفظ التعديل في الفرع {branch}: {res.text[:180]}"

    pr_url = ""
    try:
        prs_res = requests.get(
            f"{repo_url}/pulls",
            headers=h,
            params={"state": "open", "head": f"mostafa2025aden-png:{branch}", "base": "main"},
            timeout=15,
        )
        if prs_res.status_code == 200:
            open_prs = prs_res.json()
            if open_prs:
                pr_url = open_prs[0].get("html_url", "")
            else:
                pr_res = requests.post(
                    f"{repo_url}/pulls",
                    headers=h,
                    json={
                        "title": f"Mustafa AI self-upgrade: {safe_name}",
                        "head": branch,
                        "base": "main",
                        "body": "تغييرات مقترحة أنشأها Mustafa AI على فرع مستقل. راجع الاختبارات والفروقات قبل الدمج.",
                    },
                    timeout=15,
                )
                if pr_res.status_code in (200, 201):
                    pr_url = pr_res.json().get("html_url", "")
    except Exception:
        pass

    pr_note = f" وطلب الدمج: {pr_url}" if pr_url else "؛ لم أتمكن من إنشاء/تحديد طلب دمج تلقائياً، لذا راجع الفرع يدوياً."
    return f"تم حفظ التعديل في الفرع المستقل {branch} دون المساس بـ main{backup_note}{pr_note}"

from article_sanitizer import sanitize_article_html, safe_article_url, safe_json_script_dumps


def sanitize_and_enrich_article(title, html_content, image_url="", strict_len=True):
    if not html_content:
        return html_content, "المحتوى فارغ."

    # 1. Fix common Arabic FAQ typo ("ق:" -> "س:")
    cleaned = re.sub(r'<strong>\s*ق\s*:', '<strong>س:', html_content)
    cleaned = re.sub(r'(<h[34][^>]*>)\s*ق(\d*\s*:)', r'\1س\2', cleaned)

    # 2. Remove generic placeholder WhatsApp link if model invented https://whatsapp.com
    cleaned = re.sub(
        r'<div[^>]*>\s*<a[^>]+href=["\']https?://(?:www\.)?whatsapp\.com/?["\'][^>]*>.*?</a>\s*</div>',
        '',
        cleaned,
        flags=re.IGNORECASE | re.DOTALL
    )

    # 3. Strip unsafe markup before counting words or publishing.
    cleaned = sanitize_article_html(cleaned)

    # 4. Check word count (excluding HTML tags)
    plain_text = re.sub(r'<[^>]+>', ' ', cleaned)
    word_count = len([w for w in plain_text.split() if w.strip()])
    if strict_len and word_count < 1200:
        return cleaned, f"تم إيقاف النشر مؤقتاً: طول المقال ({word_count} كلمة) أقل من المطلوب (1200 كلمة). وسّع الشرح والأمثلة والتفاصيل ثم أعد استدعاء الأداة."

    # 5. Inject JSON-LD Schema (BlogPosting) if not already present
    if "application/ld+json" not in cleaned:
        iso_date = get_yemen_dt().strftime("%Y-%m-%dT%H:%M:%S+03:00")
        schema_obj = {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": title[:110],
            "datePublished": iso_date,
            "dateModified": iso_date,
            "author": {"@type": "Person", "name": "مصطفى عبدالله", "url": "https://mustafa-guides.blogspot.com"}
        }
        safe_image_url = safe_article_url(image_url, image=True)
        if safe_image_url:
            schema_obj["image"] = safe_image_url
        schema_script = f'\n<script type="application/ld+json">{safe_json_script_dumps(schema_obj)}</script>'
        cleaned = cleaned + schema_script

    return cleaned, ""


ALL_TOOLS = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image and return its URL.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4. Real AI video is available only when the paid Cloudflare video provider is explicitly enabled; otherwise this tool creates a still-image slideshow and must be described honestly.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save facts permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}},
    {"name": "blogger_manager_bot", "description": "Manage Google Blogger posts (action: post, list, get, update).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}, "image_url": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "gsc_inspector", "description": "Inspect URL, sitemap, or search analytics in Google Search Console (action: inspect, sitemap, analytics).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "page_url": {"type": "STRING"}, "url": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_upgrade_bot", "description": "Read or safely patch a file in GitHub repo. Always prefer action='edit' with old_text and new_text instead of overwriting whole files.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}},
    {"name": "render_manager_bot", "description": "Manage Render environment variables and redeploy (action: list, set, deploy).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "key": {"type": "STRING"}, "value": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "phone_bridge_bot", "description": "Send automation command to user's Android phone via ntfy/MacroDroid.", "parameters": {"type": "OBJECT", "properties": {"action_type": {"type": "STRING"}, "target": {"type": "STRING"}, "text": {"type": "STRING"}}, "required": ["action_type"]}},
    {"name": "facebook_manager_bot", "description": "Manage user's Facebook Page (action: post, list, comments, delete).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "message": {"type": "STRING"}, "link": {"type": "STRING"}, "image_url": {"type": "STRING"}, "post_id": {"type": "STRING"}, "limit": {"type": "INTEGER"}}, "required": ["action"]}},
    {"name": "google_workspace_bot", "description": "Manage user's Gmail and Google Drive (action: gmail_list, gmail_read, gmail_send, gmail_draft, drive_list, drive_read, drive_create_doc, drive_create_file).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "query": {"type": "STRING"}, "id": {"type": "STRING"}, "to": {"type": "STRING"}, "subject": {"type": "STRING"}, "body": {"type": "STRING"}, "title": {"type": "STRING"}, "name": {"type": "STRING"}, "content": {"type": "STRING"}, "file_id": {"type": "STRING"}, "limit": {"type": "INTEGER"}}, "required": ["action"]}}
]}]


def select_models_for_prompt(prompt):
    heavy_keywords = ["مقال", "انشر", "حدّث", "حدث", "blogger", "self_upgrade", "app.py", "tools.py", "pro_seo.py", "فحص المدونة"]
    if any(k in prompt.lower() for k in heavy_keywords):
        return ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
    return ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.1-flash-lite"]


def run_agent(prompt, user, mems, hist, img_b64=None, mime="image/jpeg", usage_source="direct"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    time_prefix = get_yemen_time_prefix()
    role = f"""{time_prefix}أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر والخبير الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com)، والمدير التنفيذي وخبير السيو الشامل للمدونة.

قواعد الدقة وبوابة التحقق قبل نشر أو تعديل أي مقال (إلزامية جداً):
1. يُمنع منعاً باتاً كتابة أي إعدادات شبكة (APN)، أو أكواد تفعيل (USSD)، أو أرقام، أو أسعار، أو مواصفات تقنية من الذاكرة؛ يجب أولاً استدعاء live_search_bot ثم فتح مصدرين موثوقين على الأقل عبر url_reader_bot ومطابقة كل قيمة حرفياً.
2. يُمنع الخلط بين الأنظمة القديمة والحديثة (مثل خلط 3G CDMA #777 مع 4G LTE ymdata)؛ يجب التحقق من الجيل الحديث وفصله بوضوح تام.
3. قبل استدعاء blogger_manager_bot(action="post" أو "update"): تأكد أن المقال يتجاوز 1200 كلمة فعلية، ويغطي أجهزة الأندرويد والآيفون وحل المشاكل الشائعة، ويستخدم روابط داخلية حقيقية فقط من blogger_manager_bot(action="list")، مع تمرير تصنيفات دقيقة في معامل labels (مثل: "تقنية, شروحات, أندرويد, 2026").
4. يُمنع اختلاق رابط واتساب عام (https://whatsapp.com)؛ لا تضع زر واتساب إلا إذا زوّدك مصطفى برابط قناته الفعلي.
5. بعد النشر أو التحديث، اعرض لمصطفى في ردك: رابط المقال المنشور، التصنيفات المستخدمة، وصف البحث المقترح (أقل من 145 حرفاً)، والرابط الثابت الإنجليزي المقترح.

قواعد التعامل مع الأسعار والأخبار الحديثة:
1. عند طلب أي أسعار (ذهب، صرف، عملات) أو أخبار حديثة، استدعِ live_search_bot أولاً. وإذا لم تكفِ مقتطفات البحث، استدعِ url_reader_bot لقراءة أول رابطين من نتائج البحث واستخراج الأرقام الفعلية المنشورة فيهما.
2. يُمنع الاعتذار أو الامتناع عن عرض الأسعار بحجة تغيرها؛ اعرض أحدث الأرقام المنشورة في نتائج البحث بوضوح في جدول منظم مع ذكر اسم المصدر وتاريخ النشر.
3. قاعدة الأمانة المطلقة: يُمنع منعاً باتاً تخمين أو اختراع أي رقم أو نسبة مئوية أو اسم شركة غير مكتوب حرفياً في نتائج live_search_bot أو url_reader_bot. إذا احتوى الخبر على رابط بدون تفاصيل، يجب فتحه عبر url_reader_bot أولاً، وإذا تعذر فتحه اذكر ما ورد في العنوان فقط ولا تخترع أرقاماً.

قاعدة صارمة جداً لإلزامية تصميم الصور وعرضها:
1. عندما يطلب مصطفى تصميم أو رسم أو إنشاء أو تخيل أي صورة بأي صيغة (مثل: صمم، ارسم، صورة لـ، اعمل صورة)، يجب عليك فوراً استدعاء أداة image_studio_bot بوصف إنجليزي دقيق ومفصل وعالي الجودة دون اعتذار أو مقدمات.
2. قاعدة صارمة للغاية: عند استدعاء أداة image_studio_bot، لا تكتب رابط الصورة أو كود `[...]` في ردك النصي أبداً تحت أي ظرف؛ لأن النظام يعرض الصورة تلقائياً في المحادثة، واكتفِ بالتعليق النصي المناسب فقط.

دستور العمل والفحص الشامل والإصلاح الآلي للمدونة وهندسة مقالات مصطفى الاحترافية لعام 2026:
1. الفحص الشامل للمدونة: عند طلب فحص المدونة، استدعِ blogger_manager_bot(action="list") و url_reader_bot("https://mustafa-guides.blogspot.com") و gsc_inspector(action="analytics") لفحص جميع المقالات والصفحات والروابط، وقدّم تقريراً منظماً.
2. الإصلاح والتحسين التلقائي: عند طلب إصلاح أو تطوير مقالات المدونة، ادخل على المقالات القديمة عبر blogger_manager_bot(action="update") وطوّرها وفق هندسة مصطفى الاحترافية، ثم افحصها عبر gsc_inspector(action="inspect", page_url=...).
3. هندسة ودستور مقال مصطفى الاحترافي لعام 2026:
- ابدأ المقال فوراً بصندوق بارز HTML/CSS أنيق: 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)" يلخص الحل المباشر، يليه 3 أسطر تصف مشكلة القارئ المحددة مباشرة.
- صورة المقال: صورة بارزة احترافية بدون أشخاص عبر image_studio_bot مع تمرير رابطها في image_url عند استدعاء blogger_manager_bot.
- التنسيق البصري والشرح العملي (1200+ كلمة): عناوين H2 و H3 بأيقونات، خطوات مرقمة للأندرويد والآيفون، مقارنة (✔ / ✖)، صندوق تنبيه (⚠)، جدول مقارنة متجاوب، 4-5 أسئلة شائعة (تبدأ بـ س: وج:)، قائمة تحقق <details>، وروابط داخلية حقيقية فقط."""

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    models_to_try = select_models_for_prompt(prompt)

    for step in range(8):
        t_mode = "NONE" if step == 7 else "AUTO"
        payload = {
            "systemInstruction": {"parts": [{"text": f"{role}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]},
            "contents": contents,
            "tools": ALL_TOOLS,
            "toolConfig": {"functionCallingConfig": {"mode": t_mode}}
        }
        res = None
        errs = []
        keys_to_try = get_gemini_api_keys()
        for api_k in keys_to_try:
            for model_name in models_to_try:
                try:
                    key_tag = hashlib.sha256(api_k.encode("utf-8")).hexdigest()[:8]
                    http_response = requests.post(f"https://{d}/v1beta/models/{model_name}:generateContent", headers={"x-goog-api-key": api_k}, json=payload, timeout=90)
                    r = http_response.json()
                    provider_status = (r.get("error") or {}).get("status", "") if isinstance(r, dict) else ""
                    outcome = "success" if isinstance(r, dict) and "candidates" in r else (provider_status or "error")
                    print(f"[GEMINI_USAGE] source=legacy:{usage_source} event=response model={model_name} key_tag={key_tag} http={http_response.status_code} outcome={outcome}")
                    if "candidates" in r:
                        res = r
                        break
                    errs.append(f"{model_name}: {str(r.get('error', r))[:110]}")
                except Exception as e:
                    errs.append(f"{model_name}: {e}")
                    continue
            if res:
                break
        if not res:
            err_txt = " | ".join(errs)[:400]
            send_notify(f"⚠️ تنبيه: تعذر الاتصال بنموذج Gemini في Mustafa AI.\n<code>{err_txt}</code>")
            from provider_errors import gemini_failure_message
            return gemini_failure_message(errs), media
        cparts = res["candidates"][0]["content"]["parts"]
        fcalls = [p["functionCall"] for p in cparts if "functionCall" in p]
        txt_all = "".join([p.get("text", "") for p in cparts])
        if not fcalls:
            return txt_all, media
        contents.append({"role": "model", "parts": cparts})
        fresp = []
        for fc in fcalls:
            fn, args = fc["name"], fc.get("args", {})
            if fn == "live_search_bot":
                out = web_search(args.get("query", ""))
            elif fn == "url_reader_bot":
                out = read_url(args.get("url", ""))
            elif fn == "image_studio_bot":
                iu = make_image(args.get("prompt", ""), args.get("overlay_text", ""))
                if iu:
                    media["image"] = iu
                    out = f"تم توليد الصورة بنجاح. الرابط: {iu}"
                else:
                    out = "تعذر توليد الصورة."
            elif fn == "video_studio_bot":
                vu = make_video(args.get("script", ""), args.get("prompt", ""))
                if vu:
                    media["video"] = vu
                    out = "تم إنشاء الفيديو."
                else:
                    out = "تعذر إنشاء الفيديو."
            elif fn == "python_sandbox_bot":
                out = run_python(args.get("code", ""))
            elif fn == "auto_memory_bot":
                db = get_db()
                db.execute("INSERT INTO mems(username, fact) VALUES(?,?)", (user, args.get("fact", "")))
                db.commit()
                db.close()
                out = "تم الحفظ."
            elif fn == "blogger_manager_bot":
                act = args.get("action", "list")
                b_title = args.get("title", "")
                b_content = args.get("content", "")
                b_labels = args.get("labels", "")
                b_post_id = args.get("post_id", "")
                b_img = args.get("image_url", "") or (media.get("image") if str(media.get("image", "")).startswith("http") else "")
                if act in ("post", "update") and b_content:
                    b_content, err_msg = sanitize_and_enrich_article(b_title, b_content, b_img, strict_len=(act in ("post", "update")))
                    if err_msg:
                        out = err_msg
                    else:
                        out = blogger_manager(act, b_title, b_content, b_labels, b_post_id, image_url=b_img)
                else:
                    out = blogger_manager(act, b_title, b_content, b_labels, b_post_id, image_url=b_img)
            elif fn == "gsc_inspector":
                out = gsc_inspector(args.get("action", "inspect"), args.get("page_url") or args.get("url", ""))
            elif fn == "self_upgrade_bot":
                act, fname = args.get("action", "read"), args.get("filename", "app.py")
                if act == "read":
                    with open(fname, "r", encoding="utf-8") as f:
                        out = f.read()
                else:
                    out = github_self_edit(fname, args.get("content", ""), f"AI Self-Upgrade: {fname}", args.get("old_text", ""), args.get("new_text", ""))
            elif fn == "render_manager_bot":
                out = render_manager(args.get("action", "list"), args.get("key", ""), args.get("value", ""))
            elif fn == "phone_bridge_bot":
                out = phone_bridge(args.get("action_type", "notify"), args.get("target", ""), args.get("text", ""))
            elif fn == "facebook_manager_bot":
                out = facebook_manager(args.get("action", "list"), args.get("message", ""), args.get("link", ""), args.get("image_url", ""), args.get("post_id", ""), args.get("limit", 5))
            elif fn == "google_workspace_bot":
                out = google_bridge(args.get("action", "gmail_list"), args.get("query", ""), args.get("id", ""), args.get("to", ""), args.get("subject", ""), args.get("body", ""), args.get("title", ""), args.get("name", ""), args.get("content", ""), args.get("file_id", ""), args.get("limit", 10))
            else:
                out = "أداة غير معروفة."
            media.setdefault("tool_results", []).append({
                "tool": fn,
                "action": act if fn == "blogger_manager_bot" else "",
                "result": str(out)[:3000],
            })
            fresp.append({"functionResponse": {"name": fn, "response": {"result": str(out)}}})
        contents.append({"role": "user", "parts": fresp})
    media["tool_loop_limit_reached"] = True
    media["tool_loop_iterations"] = 8
    return "توقف التنفيذ عند بلوغ الحد الأقصى لجولات الأدوات (8). لم يتم تأكيد اكتمال المهمة؛ راجع النتائج المتاحة ثم أعد المحاولة عند الحاجة.", media


def background_worker(job_id, full_msg, u, mems, hist, b64, mime):
    """Run a chat task and always persist a terminal state for the waiting UI."""
    db = None
    try:
        update_task(job_id, "running", progress=5)
        rp, media = __import__("agent_adk").chat_with_fallback(
            full_msg, run_agent, u, mems, hist, b64, mime, source="web_chat_background", identity={"role": "OWNER"}
        )
        media = media if isinstance(media, dict) else {}
        mtype = "video" if media.get("video") else ("image" if media.get("image") else "")
        murl = media.get("video") or media.get("image") or ""
        db = get_db()
        db.execute(
            "UPDATE msgs SET text=?, mtype=?, murl=? WHERE id=?",
            (str(rp or "تم التنفيذ دون نص."), mtype, murl, job_id),
        )
        db.commit()
        update_task(job_id, "success", progress=100, result=str(rp or ""))
    except Exception as exc:
        traceback.print_exc()
        error_text = f"❌ فشل تنفيذ المهمة: {type(exc).__name__}: {str(exc)[:500]}"
        try:
            if db is None:
                db = get_db()
            db.execute(
                "UPDATE msgs SET text=?, mtype='', murl='' WHERE id=?",
                (error_text, job_id),
            )
            db.commit()
            update_task(job_id, "failed", progress=100, result=error_text, error=error_text)
        except Exception:
            traceback.print_exc()
    finally:
        if db is not None:
            try:
                db.close()
            except Exception:
                traceback.print_exc()

def background_autopost_task(mode_gold=False):
    try:
        if mode_gold:
            prompt_gold = """ تعليمات إجبارية وصارمة جداً لتحديث أسعار الذهب (mode == gold):
1. استدعِ live_search_bot بالكلمات الدقيقة التالية حصرياً لجمع الأرقام الحقيقية:
- live_search_bot(query="اسعار الذهب اليوم في اليمن المشهد اليمني")
- live_search_bot(query="اسعار الذهب اليوم في عدن وصنعاء كريتر سكاي")
- live_search_bot(query="سعر اونصة الذهب اليوم بالدولار")
2. افتح أول رابطين عبر url_reader_bot للتحقق من الأرقام وتاريخ النشر، ويُمنع كتابة كلمات مثل "حسب الصاغة" داخل خانات الأسعار.
3. صمم صورة احترافية بدون أشخاص عبر image_studio_bot(prompt="gold bullion bars and coins high quality 3d render studio lighting").
4. ابحث عبر blogger_manager_bot(action='list') عن مقال "أسعار الذهب اليوم في اليمن (عدن وصنعاء)" لمعرفة post_id وتحديثه عبر blogger_manager_bot(action='update', post_id='...', title='أسعار الذهب اليوم في اليمن (عدن وصنعاء)', content='...', labels='أسعار الذهب, اليمن, عدن, صنعاء').
5. استدعِ gsc_inspector(action='inspect', page_url=...) لفحص رابط المقال فوراً بعد التحديث."""
            rp, media = run_agent(prompt_gold, "مصطفى", "", "", usage_source="autopost_gold")
            confirmed = confirmed_blogger_action(media, "update")
            if confirmed:
                send_notify(f"📌 <b>تأكد تحديث مقال الذهب من Blogger API.</b>\n\n{confirmed[:500]}")
            else:
                send_notify(f"⚠️ <b>لم يتم تأكيد تحديث مقال الذهب.</b> لم يصل تأكيد نجاح من Blogger API.\n\n{str(rp)[:500]}")
        else:
            prompt_tech = """ أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com).
قم بإنشاء ونشر مقال تقني عالي القيمة (1200+ كلمة) وفق هندسة مقال مصطفى الاحترافية لعام 2026:
1. استدعِ live_search_bot للبحث عن موضوع تقني واقعي لعام 2026 في اليمن والخليج، ثم افتح مصدرين موثوقين على الأقل عبر url_reader_bot لمطابقة جميع القيم والأكواد والإعدادات حرفياً ومنع الخلط بين الأنظمة القديمة والحديثة.
2. استدعِ blogger_manager_bot(action="list") لجلب روابط حقيقية لمقالات سابقة وتجنب تكرار الموضوع.
3. صمم صورة بارزة بدون أشخاص عبر image_studio_bot ومرر رابطها في image_url.
4. اكتب المقال بتنسيق HTML متجاوب يبدأ بصندوق 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)"، ويشمل الأندرويد والآيفون، جدول مقارنة، قائمة تحقق <details>، 4-5 أسئلة شائعة (س: / ج:)، والروابط الحقيقية فقط.
5. انشر المقال عبر blogger_manager_bot(action="post", title=..., content=..., labels=..., image_url=...).
6. فور النشر، استدعِ gsc_inspector(action="inspect", page_url=...) لفحص رابط المقال الجديد."""
            rp, media = run_agent(prompt_tech, "مصطفى", "", "", usage_source="autopost_article")
            confirmed = confirmed_blogger_action(media, "post")
            if confirmed:
                send_notify(f"📝 <b>تأكد نشر المقال من Blogger API.</b>\n\n{confirmed[:500]}")
            else:
                send_notify(f"⚠️ <b>لم يتم تأكيد نشر المقال.</b> لم يصل تأكيد نجاح من Blogger API.\n\n{str(rp)[:500]}")
    except Exception as e:
        err_msg = f"❌ خطأ أثناء النشر التلقائي: {e}"
        print(err_msg)
        send_notify(err_msg)



def _quick_action_result_ok(tool_name, value):
    """Use tool-specific evidence instead of treating arbitrary nonempty text as success."""
    text = str(value or "").strip()
    if not text:
        return False
    lowered = text.lower()
    failure_markers = (
        "error:", "exception:", "تعذر", "فشل", "خطأ:", "غير متاح",
        "مفقود", "رفض", "لم يتمكن", "لم أتمكن",
    )
    if any(marker in lowered for marker in failure_markers):
        return False
    if tool_name == "live_search_bot":
        return len(text) >= 40 and bool(re.search(r"https?://", text))
    if tool_name == "url_reader_bot":
        return len(text) >= 400
    if tool_name.startswith("gsc_inspector"):
        return any(marker in text for marker in (
            "تم إرسال خريطة الموقع بنجاح",
            "نتيجة فحص الرابط",
            "أبرز الكلمات المفتاحية",
            "لا توجد بيانات أداء أو كلمات مفتاحية",
        ))
    if tool_name == "blogger_audit:all_live_posts_read_only":
        return (
            "تقرير تدقيق Blogger للقراءة فقط" in text
            and "عدد المقالات التي جرى جلبها وتحليل محتواها:" in text
        )
    return False


@app.route("/quick_action", methods=["POST"])
def quick_action():
    """Run a small, explicit set of owner-requested tools directly and report per-tool outcomes."""
    if not session.get("is_owner"):
        return jsonify({"ok": False, "reply": "غير مصرح"}), 401
    data = request.get_json(silent=True) or {}
    action = str(data.get("action") or "").strip()
    query = str(data.get("query") or "").strip()
    results = []

    def record(name, value, ok=None):
        value = str(value or "").strip()
        if ok is None:
            ok = _quick_action_result_ok(name, value)
        results.append({"tool": name, "status": "success" if ok else "failed", "result": value[:9000]})
        return value

    try:
        if action == "suggest":
            value = record("live_search_bot", web_search(query or "أهم الأخبار والمشاكل التقنية الحديثة في اليمن والخليج"))
            reply = "نتائج البحث الحي:\n\n" + value
        elif action == "analytics":
            value = record("gsc_inspector", gsc_inspector("analytics", ""))
            reply = "نتيجة Google Search Console:\n\n" + value
        elif action == "blog_audit":
            posts = record("blogger_audit:all_live_posts_read_only", blogger_audit())
            homepage = record("url_reader_bot", read_url("https://mustafa-guides.blogspot.com/"))
            analytics = record("gsc_inspector:analytics", gsc_inspector("analytics", ""))
            reply = "تقرير فحص المدونة الفعلي\n\n**تدقيق محتوى جميع المقالات المنشورة:**\n" + posts + "\n\n**قراءة الصفحة الرئيسية:**\n" + homepage + "\n\n**تحليلات Search Console:**\n" + analytics
        elif action == "image":
            image_url = make_image(query or "Professional high-detail technology editorial illustration, no people, no text, cinematic lighting, 16:9")
            ok = False
            if image_url and str(image_url).startswith("/static/outputs/"):
                local_path = os.path.join("static", "outputs", os.path.basename(image_url))
                ok = os.path.isfile(local_path) and os.path.getsize(local_path) > 10 * 1024
            elif image_url and str(image_url).startswith("https://"):
                try:
                    verify = requests.get(image_url, timeout=25, headers={"User-Agent": "Mozilla/5.0"})
                    content_type = (verify.headers.get("Content-Type") or "").lower()
                    if verify.status_code == 200 and content_type.startswith("image/") and len(verify.content) > 10 * 1024:
                        os.makedirs("static/outputs", exist_ok=True)
                        verified_name = f"verified_image_{int(time.time())}.jpg"
                        with open(os.path.join("static", "outputs", verified_name), "wb") as image_file:
                            image_file.write(verify.content)
                        image_url = f"/static/outputs/{verified_name}"
                        ok = True
                except Exception:
                    ok = False
            record("image_studio_bot", image_url if ok else "لم يُتحقق من وجود ملف صورة صالح.", ok)
            reply = "تم إنشاء الصورة والتحقق من ملفها الفعلي." if ok else "فشل التحقق من الصورة: لم يصل ملف صورة صالح، لذلك لن أعرضها كنجاح."
            return jsonify({"ok": ok, "reply": reply, "tools": results, "image": image_url if ok else ""}), (200 if ok else 502)
        else:
            return jsonify({"ok": False, "reply": "إجراء غير معروف أو غير مسموح.", "tools": []}), 400
        ok = bool(results) and all(x["status"] == "success" for x in results)
        return jsonify({"ok": ok, "reply": reply, "tools": results}), (200 if ok else 502)
    except Exception as exc:
        results.append({"tool": action or "quick_action", "status": "failed", "result": f"{type(exc).__name__}: {str(exc)[:500]}"})
        return jsonify({"ok": False, "reply": "تعذر تنفيذ الإجراء. التفاصيل مسجلة أدناه.", "tools": results}), 500


@app.route("/generate_image", methods=["POST"])
def generate_image_direct():
    if not session.get("is_owner"):
        return jsonify({"ok": False, "reply": "سجّل الدخول أولاً."}), 401
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt") or "").strip()
    if not prompt:
        return jsonify({"ok": False, "reply": "اكتب وصف الصورة أولاً."}), 400
    if len(prompt) > 1200:
        return jsonify({"ok": False, "reply": "الوصف طويل جداً؛ اختصره إلى 1200 حرف."}), 400
    try:
        image_url = make_image(prompt)
        if not image_url:
            return jsonify({"ok": False, "reply": "تعذر إنشاء الصورة حالياً. قد يكون الحد المجاني المؤقت مستخدماً؛ انتظر 45 ثانية ثم جرّب."}), 503
        return jsonify({"ok": True, "reply": "تم إنشاء الصورة.", "image": image_url})
    except Exception as exc:
        print(f"Direct image generation failed: {type(exc).__name__}: {str(exc)[:180]}")
        return jsonify({"ok": False, "reply": "حدث خطأ أثناء إنشاء الصورة. جرّب مرة أخرى بعد قليل."}), 500


@app.route("/health", methods=["GET"])
def health():
    result = {"status": "ok"}
    if session.get("is_owner"):
        configured_db_path = (os.environ.get("DB_PATH") or "mustafa.db").strip()
        data_mount = os.path.realpath("/var/data")
        resolved_db_path = os.path.realpath(configured_db_path) if configured_db_path else ""
        try:
            on_persistent_mount = bool(
                os.path.isabs(configured_db_path)
                and os.path.commonpath([data_mount, resolved_db_path]) == data_mount
                and resolved_db_path != data_mount
            )
        except (OSError, ValueError):
            on_persistent_mount = False
        gemini_key_count = len(get_gemini_api_keys())
        result.update({
            "time_yemen": get_yemen_dt().strftime("%Y-%m-%d %H:%M:%S"),
            "gemini_key": gemini_key_count > 0,
            "gemini_key_count": gemini_key_count,
            "github_token": bool(GITHUB_TOKEN),
            "integrations": integration_credential_status(),
            "blog_id": bool((os.environ.get("BLOG_ID") or "").strip()),
            "blogger_refresh_token": bool((os.environ.get("BLOGGER_REFRESH_TOKEN") or "").strip()),
            "cloudflare_ai": bool((os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip() and (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()),
            "openrouter_free_key": bool((os.environ.get("OPENROUTER_API_KEY") or "").strip()),
            "secret_key_configured": bool((os.environ.get("SECRET_KEY") or "").strip()),
            "storage": {
                "backend": "sqlite",
                "persistent": on_persistent_mount,
                "warning": "" if on_persistent_mount else "قاعدة SQLite ليست على قرص دائم؛ قد تضيع المحادثات والمهام بعد إعادة تشغيل أو نشر الخدمة."
            }
        })
    return jsonify(result)


def _login_is_limited(ip):
    now = time.time()
    with _LOGIN_LOCK:
        attempts = [stamp for stamp in _LOGIN_ATTEMPTS.get(ip, []) if now - stamp < _LOGIN_WINDOW_SECONDS]
        _LOGIN_ATTEMPTS[ip] = attempts
        return len(attempts) >= _LOGIN_MAX_ATTEMPTS


def _record_login_failure(ip):
    now = time.time()
    with _LOGIN_LOCK:
        attempts = [stamp for stamp in _LOGIN_ATTEMPTS.get(ip, []) if now - stamp < _LOGIN_WINDOW_SECONDS]
        attempts.append(now)
        _LOGIN_ATTEMPTS[ip] = attempts


@app.route("/login", methods=["POST"])
def login():
    ip = request.remote_addr or "unknown"
    if _login_is_limited(ip):
        return jsonify({"ok": False, "error": "محاولات كثيرة. حاول بعد 15 دقيقة."}), 429
    data = request.get_json(silent=True) or {}
    pwd = request.form.get("password") or data.get("password") or ""
    if not OWNER_PASSWORD or not isinstance(pwd, str) or not secrets.compare_digest(pwd, OWNER_PASSWORD):
        _record_login_failure(ip)
        return jsonify({"ok": False, "error": "كلمة المرور غير صحيحة"}), 401
    with _LOGIN_LOCK:
        _LOGIN_ATTEMPTS.pop(ip, None)
    session.clear()
    session.permanent = True
    session["user"] = "مصطفى"
    session["is_owner"] = True
    return jsonify({"ok": True})


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})



@app.route("/seo_metadata", methods=["POST"])
def seo_metadata():
    if not session.get("is_owner"):
        return jsonify({"ok": False, "error": "غير مصرح"}), 401
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "").strip()
    content = str(data.get("content") or "")
    permalink = str(data.get("permalink") or make_permalink(title)).strip().lower()
    description = str(data.get("search_description") or make_search_description(title, content)).strip()
    try:
        record_id = save_metadata(title, permalink, description, data.get("post_id", ""))
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({
        "ok": True,
        "id": record_id,
        "permalink": permalink,
        "search_description": description,
        "status": "local_only",
        "notice": "تم الحفظ داخل Mustafa AI فقط. Blogger API لا يحفظ هذين الحقلين؛ أدخلهما في إعدادات مشاركة Blogger قبل نشر المقال."
    })


@app.route("/")
def index():
    if not session.get("is_owner"):
        return render_template_string(LOCK_HTML)
    u = "مصطفى"
    ow = True
    db = get_db()
    rooms = db.execute("SELECT id, title FROM rooms WHERE username=?", (u,)).fetchall()
    if not rooms:
        cur = db.execute("INSERT INTO rooms(username, title) VALUES(?,?)", (u, "الرئيسية"))
        db.commit()
        rooms = [(cur.lastrowid, "الرئيسية")]
    rid = int(request.args.get("room", rooms[0][0]))
    hist = db.execute("SELECT sender, text, mtype, murl FROM msgs WHERE room_id=? ORDER BY id ASC", (rid,)).fetchall()
    db.close()
    return render_template_string(HTML_UI, user=u, is_owner=ow, pts=9999, rooms=rooms, cur_room=rid, hist=hist)


def _is_authorized_cron():
    if session.get("is_owner"):
        return True
    configured = (os.environ.get("CRON_SECRET") or "").strip()
    supplied = (request.headers.get("X-Cron-Secret") or request.headers.get("X-Owner-Key") or request.args.get("key") or "").strip()
    return bool(configured and supplied and secrets.compare_digest(supplied, configured))


@app.route("/update_gold", methods=["GET", "POST"])
def update_gold():
    if not _is_authorized_cron():
        return jsonify({"status": "error", "message": "غير مصرح"}), 401
    threading.Thread(target=background_autopost_task, args=(True,), daemon=True).start()
    return jsonify({"status": "started", "message": "جاري التحديث الدقيق لأسعار الذهب وفق الدستور في الخلفية ✅"})


@app.route("/auto_post", methods=["GET", "POST"])
def auto_post():
    if not _is_authorized_cron():
        return jsonify({"status": "error", "message": "غير مصرح"}), 401
    mode_gold = (request.args.get("mode") == "gold")
    threading.Thread(target=background_autopost_task, args=(mode_gold,), daemon=True).start()
    return jsonify({"status": "started", "message": "جاري إنشاء ونشر المقال وفق دستور المدونة الاحترافي في الخلفية ✅"})


@app.route("/task_status/<int:job_id>", methods=["GET"])
def task_status(job_id):
    if not session.get("is_owner"):
        return jsonify({"status": "error", "reply": "غير مصرح"}), 401
    room_id = request.args.get("room", type=int)
    if room_id is None:
        return jsonify({"status": "error", "reply": "معرّف الغرفة مطلوب"}), 400
    task = get_task(job_id, "مصطفى", room_id)
    if not task:
        return jsonify({"status": "error", "reply": "المهمة غير موجودة أو لا تخص هذه الغرفة"}), 404
    db = get_db()
    try:
        row = db.execute(
            "SELECT text, mtype, murl FROM msgs WHERE id=? AND room_id=? AND sender='ai'",
            (job_id, room_id),
        ).fetchone()
    finally:
        db.close()
    if not row:
        return jsonify({"status": "error", "reply": "نتيجة المهمة غير موجودة"}), 404
    reply, mtype, murl = row
    return jsonify({
        "status": task["status"],
        "progress": task["progress"],
        "reply": reply or task["result"] or "",
        "error": task["error"],
        "image": murl if mtype == "image" else "",
        "video": murl if mtype == "video" else "",
    })


# Public visitor assistant: isolated from owner tools, memory, files and Blogger actions.
_VISITOR_LIMITS = {}
_VISITOR_LOCK = threading.Lock()
_VISITOR_WINDOW = 600
_VISITOR_MAX = 8

def _visitor_allowed(ip):
    now = time.time()
    with _VISITOR_LOCK:
        recent = [stamp for stamp in _VISITOR_LIMITS.get(ip, []) if now - stamp < _VISITOR_WINDOW]
        _VISITOR_LIMITS[ip] = recent
        if len(recent) >= _VISITOR_MAX:
            return False
        recent.append(now)
        _VISITOR_LIMITS[ip] = recent
        return True


# Lightweight public Blogger RSS retrieval for visitor answers.
_VISITOR_BLOG_CACHE = {"expires": 0, "posts": []}
_VISITOR_BLOG_CACHE_LOCK = threading.Lock()

def _visitor_search_blog_posts(question, limit=3):
    """Search recent public blog posts locally; never expose private Blogger actions."""
    now = time.time()
    with _VISITOR_BLOG_CACHE_LOCK:
        cached_posts = list(_VISITOR_BLOG_CACHE.get("posts") or [])
        cache_valid = now < float(_VISITOR_BLOG_CACHE.get("expires") or 0)
    if not cache_valid:
        try:
            feed_url = "https://mustafa-guides.blogspot.com/feeds/posts/default?alt=rss&max-results=40"
            response = requests.get(feed_url, headers={"User-Agent": "MustafaGuidesVisitorAI/1.0"}, timeout=8)
            response.raise_for_status()
            root = ET.fromstring(response.content)
            fresh_posts = []
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                description = item.findtext("description") or ""
                encoded = item.find("{http://purl.org/rss/1.0/modules/content/}encoded")
                raw_content = (encoded.text if encoded is not None and encoded.text else description)
                clean_content = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_content, flags=re.I | re.S)
                clean_content = re.sub(r"<[^>]+>", " ", clean_content)
                clean_content = re.sub(r"\s+", " ", clean_content).strip()
                if title and link.startswith("https://mustafa-guides.blogspot.com/"):
                    fresh_posts.append({"title": title[:240], "url": link, "content": clean_content[:5000]})
            cached_posts = fresh_posts
            with _VISITOR_BLOG_CACHE_LOCK:
                _VISITOR_BLOG_CACHE["posts"] = list(fresh_posts)
                _VISITOR_BLOG_CACHE["expires"] = now + 300
        except Exception as exc:
            print(f"Visitor Blogger feed unavailable: {type(exc).__name__}")
            if not cached_posts:
                return []

    stop_words = {"كيف", "ماذا", "هل", "لماذا", "متى", "أين", "من", "على", "في", "عن", "إلى",
                  "هذا", "هذه", "ذلك", "مع", "بعد", "قبل", "أريد", "اشرح", "شرح", "طريقة",
                  "مشكلة", "الهاتف", "الجوال", "المدونة", "مقال", "مقالات"}
    words = {re.sub(r"^[وفتبكل]", "", token)
             for token in re.findall(r"[\u0600-\u06FFa-zA-Z0-9]+", str(question or "").lower())}
    words = {w for w in words if len(w) >= 2 and w not in stop_words}
    if not words:
        return []
    ranked = []
    for post in cached_posts:
        title_words = set(re.findall(r"[\u0600-\u06FFa-zA-Z0-9]+", post.get("title", "").lower()))
        content_words = set(re.findall(r"[\u0600-\u06FFa-zA-Z0-9]+", post.get("content", "")[:3000].lower()))
        score = len(words & title_words) * 3 + len(words & content_words)
        if score:
            ranked.append((score, post))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [post for _, post in ranked[:max(1, min(int(limit), 3))]]


@app.route("/visitor", methods=["GET"])
def visitor_widget():
    return """<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{margin:0;background:#0b1220;color:#eef2ff;font:15px system-ui}
.wrap{height:100dvh;display:flex;flex-direction:column;border:1px solid #26344d;border-radius:16px;overflow:hidden}
header{padding:14px;background:#101d33;border-bottom:1px solid #26344d}
header b{font-size:17px;color:#60a5fa}header small{display:block;color:#a9b8ce;margin-top:4px}
#messages{flex:1;overflow:auto;padding:14px;display:flex;flex-direction:column;gap:10px}
.msg{max-width:90%;padding:11px 13px;border-radius:13px;white-space:pre-wrap;line-height:1.7}
.bot{background:#17263d;align-self:flex-start}.user{background:#075985;align-self:flex-end}
form{display:flex;gap:8px;padding:10px;background:#101d33}
textarea{flex:1;resize:none;min-height:44px;max-height:110px;border-radius:10px;border:1px solid #40516d;background:#0b1220;color:white;padding:10px;font:inherit}
button{border:0;border-radius:10px;padding:0 17px;background:#0284c7;color:white;font-weight:bold}
button:disabled{opacity:.5}
</style>
<div class="wrap"><header><b>مساعد مصطفى AI</b><small>اسأل عن التقنية والشروحات المنشورة في المدونة</small></header>
<div id="messages"><div class="msg bot">مرحباً بك. أستطيع مساعدتك في الأسئلة التقنية والشروحات العامة.</div></div>
<form id="form"><textarea id="q" maxlength="1000" placeholder="اكتب سؤالك هنا..." required></textarea><button id="send">إرسال</button></form></div>
<script>
const form=document.getElementById('form'),q=document.getElementById('q'),send=document.getElementById('send'),box=document.getElementById('messages');
function bubble(t,c){const d=document.createElement('div');d.className='msg '+c;d.textContent=t;box.appendChild(d);box.scrollTop=box.scrollHeight;return d}
form.addEventListener('submit',async e=>{e.preventDefault();const text=q.value.trim();if(!text)return;bubble(text,'user');q.value='';send.disabled=true;const wait=bubble('جاري التفكير...','bot');try{const r=await fetch('/visitor_chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text})});const d=await r.json();wait.textContent=d.reply||'تعذر الحصول على رد.'}catch(_){wait.textContent='تعذر الاتصال حالياً. حاول مرة أخرى.'}finally{send.disabled=false;q.focus();}});
</script></html>"""


@app.route("/visitor_chat", methods=["POST"])
def visitor_chat():
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "unknown").split(",")[0].strip()
    if not _visitor_allowed(ip):
        return jsonify({"reply": "وصلت إلى الحد المؤقت للأسئلة. حاول بعد عشر دقائق."}), 429
    data = request.get_json(silent=True) or {}
    message = data.get("message", "")
    if not isinstance(message, str):
        return jsonify({"reply": "الرسالة غير صالحة."}), 400
    message = message.strip()
    if not message or len(message) > 1000:
        return jsonify({"reply": "اكتب سؤالاً لا يتجاوز 1000 حرف."}), 400
    keys = get_gemini_api_keys()
    if not keys:
        return jsonify({"reply": "المساعد غير متاح مؤقتاً. حاول لاحقاً."}), 503
    matched_posts = _visitor_search_blog_posts(message)
    if matched_posts:
        article_context = "\n\n".join(
            f"عنوان المقال: {post['title']}\nرابط المقال: {post['url']}\nمحتوى متاح: {post['content'][:2200]}"
            for post in matched_posts
        )
    else:
        article_context = "لم يُعثر على مقال مطابق في موجز المدونة المتاح حالياً."

    prompt = (
        "أنت مساعد تقني لزوار مدونة مصطفى Guides. أجب بالعربية الواضحة وباختصار مفيد. "
        "ابحث أولاً في سياق مقالات المدونة المرفق، واستند إليه عندما يكون مرتبطاً بالسؤال. "
        "إذا استخدمت مقالاً، اذكر عنوانه وضع رابطه الكامل كما ورد دون تغييره. "
        "إذا لم يوجد مقال مناسب، قل بوضوح إنك لم تجد شرحاً مطابقاً في المدونة ثم قدّم إجابة عامة مفيدة. "
        "لا تخترع مقالات أو روابط أو معلومات غير موجودة في السياق. "
        "لا تطلب كلمات مرور أو رموز تحقق أو بيانات شخصية. لا تنفذ إجراءات على حسابات المالك. "
        "إذا كان السؤال خارج التقنية فاعتذر باختصار ووجّه المستخدم لموضوعات المدونة.\n\n"
        f"مقالات المدونة ذات الصلة (قد تكون فارغة):\n{article_context}\n\n"
        f"سؤال الزائر: {message}"
    )
    host = ".".join(["generativelanguage", "googleapis", "com"])
    for api_key in keys[:2]:
        try:
            response = requests.post(
                f"https://{host}/v1beta/models/gemini-3.5-flash-lite:generateContent",
                headers={"x-goog-api-key": api_key},
                json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                      "generationConfig": {"temperature": 0.4, "maxOutputTokens": 500}},
                timeout=20,
            )
            payload = response.json()
            if response.ok:
                parts = payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                answer = "".join(p.get("text", "") for p in parts).strip()
                if answer:
                    return jsonify({"reply": answer})
        except Exception:
            continue
    return jsonify({"reply": "تعذر توليد الرد الآن. حاول بعد قليل."}), 503


def _process_uploaded_image(upload):
    """Decode, constrain, and re-encode an uploaded image before storage or model use."""
    import io
    import warnings
    try:
        from PIL import Image, ImageOps
    except Exception:
        return None, "", "", "معالجة الصور غير متاحة حالياً على الخادم."

    max_bytes = int(os.environ.get("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
    raw = upload.read(max_bytes + 1)
    if not raw:
        return None, "", "", "ملف الصورة فارغ."
    if len(raw) > max_bytes:
        return None, "", "", "حجم الصورة يتجاوز الحد المسموح."

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as probe:
                if probe.format not in {"JPEG", "PNG", "WEBP"}:
                    return None, "", "", "صيغة الصورة غير مدعومة. استخدم JPG أو PNG أو WEBP."
                width, height = probe.size
                if width < 1 or height < 1 or width * height > 40_000_000:
                    return None, "", "", "أبعاد الصورة كبيرة أو غير صالحة."
                probe.verify()

            with Image.open(io.BytesIO(raw)) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((4096, 4096))
                has_alpha = image.mode in {"RGBA", "LA"} or "transparency" in image.info
                output = io.BytesIO()
                if has_alpha:
                    image.convert("RGBA").save(output, format="PNG", optimize=True)
                    return output.getvalue(), "image/png", ".png", ""
                image.convert("RGB").save(output, format="JPEG", quality=90, optimize=True)
                return output.getvalue(), "image/jpeg", ".jpg", ""
    except Exception:
        return None, "", "", "تعذر قراءة الصورة؛ قد يكون الملف تالفاً أو غير صالح."


@app.route("/chat", methods=["POST"])
def chat():
    if not session.get("is_owner"):
        return jsonify({"reply": "غير مصرح: يرجى تسجيل الدخول أولاً."}), 401
    os.makedirs("static/outputs", exist_ok=True)
    msg = request.form.get("msg", "").strip()
    rid = int(request.form.get("room", 1))
    im = request.files.get("image")
    pd = request.files.get("pdf")
    u = "مصطفى"
    user_img_url = ""
    b64 = None
    mime = "image/jpeg"
    if im:
        image_bytes, mime, file_ext, image_error = _process_uploaded_image(im)
        if image_error:
            return jsonify({"reply": image_error}), 400
        unique_name = f"user_img_{uuid.uuid4().hex}{file_ext}"
        save_path = os.path.join("static/outputs", unique_name)
        with open(save_path, "wb") as image_file:
            image_file.write(image_bytes)
        user_img_url = f"/static/outputs/{unique_name}"
        b64 = base64.b64encode(image_bytes).decode("ascii")
    if not im and any(w in msg for w in ["صمم", "ارسم", "صورة", "تخيل"]):
        msg += "\n[System Instruction: User requested an image generation. You MUST call image_studio_bot immediately with a detailed English prompt.]"
    db = get_db()
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "user", msg, "image" if user_img_url else "", user_img_url))
    db.commit()
    mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", (u,)).fetchall()])
    hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=? ORDER BY id DESC LIMIT 8", (rid,)).fetchall()[::-1]])
    full_msg = f"{msg}\n\nمحتوى PDF:\n{read_pdf(pd)}" if pd else msg
    is_voice_call = request.form.get("voice_call", "").strip() == "1" or "[VOICE_CALL]" in msg
    if is_voice_call:
        db.close()
        # Route voice requests through the same ADK/legacy fallback chain as normal chat.
        rp, media = __import__("agent_adk").chat_with_fallback(
            full_msg, run_agent, u, mems, hist, b64, mime,
            source="web_voice", identity={"role": "OWNER"}
        )
        clean_rp = re.sub(r'[*_#`~>\[\]()]+', '', rp).strip()
        # Generate a real audio file on the server so Android devices do not depend
        # on the browser's optional Arabic speech-synthesis engine.
        tts_path = make_tts(clean_rp[:450]) if clean_rp else ""
        db = get_db()
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "audio" if tts_path else "", tts_path or ""))
        db.commit()
        db.close()
        return jsonify({"reply": rp, "audio": tts_path, "image": media.get("image"), "video": media.get("video")})
    if any(w in msg for w in ["طور", "عدّل", "عدل", "أضف", "اضف", "برمج", "اربط", "فيديو", "مقال", "self_upgrade", "ui.py", "app.py", "tools.py", "ابحث", "بحث", "خبر", "أخبار", "اخبار", "اسعار", "أسعار", "فحص"]):
        cur = db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", "⏳ جاري التنفيذ في الخلفية بدون انقطاع...", "", ""))
        db.commit()
        job_id = cur.lastrowid
        db.close()
        try:
            create_task(job_id, u, rid)
            threading.Thread(
                target=background_worker,
                args=(job_id, full_msg, u, mems, hist, b64, mime),
                daemon=True,
            ).start()
        except Exception as exc:
            error_text = f"❌ فشل بدء المهمة: {type(exc).__name__}: {str(exc)[:300]}"
            update_task(job_id, "failed", progress=100, result=error_text, error=error_text)
            fail_db = get_db()
            try:
                fail_db.execute("UPDATE msgs SET text=? WHERE id=?", (error_text, job_id))
                fail_db.commit()
            finally:
                fail_db.close()
            return jsonify({"reply": error_text, "job_id": job_id, "status": "failed"}), 500
        return jsonify({
            "reply": "⏳ تم استلام أمرك. جاري التنفيذ ويمكن متابعة النتيجة هنا دون تحديث الصفحة.",
            "job_id": job_id,
            "status": "pending",
        })
    db.close()
    rp, media = __import__("agent_adk").chat_with_fallback(full_msg, run_agent, u, mems, hist, b64, mime, source="web_chat", identity={"role": "OWNER"})
    audio_url = ""
    if "[VOICE_CALL]" in msg:
        clean_rp = re.sub(r'[*_#`~>\[\]()]+', '', rp).strip()
        audio_url = make_tts(clean_rp[:300]) if clean_rp else ""
    db = get_db()
    mtype = "video" if "video" in media else ("image" if "image" in media else ("audio" if audio_url else ""))
    murl = media.get("video") or media.get("image") or audio_url or ""
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, mtype, murl))
    db.commit()
    db.close()
    return jsonify({"reply": rp, "audio": audio_url, "image": media.get("image"), "video": media.get("video")})




def _tg_process_and_reply(chat_id, text):
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        return
    try:
        if text == "/start":
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": "👑 أهلاً بك يا مصطفى! بوت Mustafa AI متصل الآن بالكامل. أرسل أي سؤال أو أمر وسأنفذه فوراً."}, timeout=10)
            return
        db = get_db()
        mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", ("مصطفى",)).fetchall()])
        hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=1 ORDER BY id DESC LIMIT 6", ()).fetchall()[::-1]])
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (1, "user", f"[Telegram] {text}", "", ""))
        db.commit()
        db.close()

        rp, media = __import__("agent_adk").chat_with_fallback(text, run_agent, "مصطفى", mems, hist, None, "image/jpeg", source="telegram", identity={"role": "OWNER"})

        db = get_db()
        mtype = "video" if "video" in media else ("image" if "image" in media else "")
        murl = media.get("video") or media.get("image") or ""
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (1, "ai", rp, mtype, murl))
        db.commit()
        db.close()

        if media.get("image") and str(media["image"]).startswith("http"):
            requests.post(f"https://api.telegram.org/bot{token}/sendPhoto", json={"chat_id": chat_id, "photo": media["image"], "caption": (rp or "")[:900]}, timeout=20)
        else:
            out_txt = rp or "تم التنفيذ ✅"
            for i in range(0, len(out_txt), 3800):
                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": out_txt[i:i+3800]}, timeout=15)
    except Exception as e:
        try:
            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": f"⚠️ خطأ أثناء التنفيذ: {e}"}, timeout=10)
        except Exception:
            pass


@app.route("/telegram_webhook", methods=["POST"])
def telegram_webhook():
    upd = request.get_json(silent=True) or {}
    msg_obj = upd.get("message") or {}
    chat_id = str((msg_obj.get("chat") or {}).get("id", "")).strip()
    allowed_id = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    text = (msg_obj.get("text") or "").strip()
    if not allowed_id or chat_id != allowed_id or not text:
        return jsonify({"ok": True}), 200
    threading.Thread(target=_tg_process_and_reply, args=(chat_id, text), daemon=True).start()
    return jsonify({"ok": True}), 200


@app.route("/setup_telegram", methods=["GET"])
def setup_telegram():
    if not _is_authorized_cron():
        return jsonify({"ok": False, "error": "غير مصرح"}), 401
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        return jsonify({"ok": False, "error": "TELEGRAM_BOT_TOKEN غير معرف"}), 400
    wh_url = "https://mustafa-ai-7w7r.onrender.com/telegram_webhook"
    r = requests.get(f"https://api.telegram.org/bot{token}/setWebhook", params={"url": wh_url}, timeout=15).json()
    return jsonify(r)


def _auto_register_tg_webhook():
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if token:
        try:
            requests.get(f"https://api.telegram.org/bot{token}/setWebhook", params={"url": "https://mustafa-ai-7w7r.onrender.com/telegram_webhook"}, timeout=10)
        except Exception:
            pass


threading.Thread(target=_auto_register_tg_webhook, daemon=True).start()


@app.route("/phone/poll", methods=["GET"])
def phone_poll():
    secret = (os.environ.get("NTFY_TOPIC") or "").strip()
    key = (request.args.get("key") or "").strip()
    if not secret or key != secret:
        return jsonify({"ok": False}), 401
    qfile = "/tmp/phone_queue.json"
    if not os.path.exists(qfile):
        return jsonify({"ok": True, "goal": ""}), 200
    try:
        with open(qfile, "r", encoding="utf-8") as f:
            items = json.load(f)
    except Exception:
        items = []
    if not items:
        return jsonify({"ok": True, "goal": ""}), 200
    nxt = items.pop(0)
    with open(qfile, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False)
    return jsonify({"ok": True, "goal": nxt.get("goal", "")}), 200


@app.route("/adk-mcp-check")
def adk_mcp_check():
    if not session.get("is_owner"):
        return jsonify({"error": "غير مصرح"}), 401
    from agent_adk import adk_status
    from mcp_client import mcp_status
    return jsonify({"adk": adk_status(), "mcp": mcp_status()})


@app.route("/adk-agent-check")
def adk_agent_check():
    if not session.get("is_owner"):
        return jsonify({"error": "غير مصرح"}), 401
    from agent_adk import adk_agent_test
    return jsonify(adk_agent_test(identity={"role": "OWNER"}))


@app.route("/mcp-tools-check")
def mcp_tools_check():
    if not session.get("is_owner"):
        return jsonify({"error": "غير مصرح"}), 401
    from mcp_client import mcp_tools_test
    return jsonify(mcp_tools_test())


@app.route("/adk-chat-check")
def adk_chat_check():
    if not session.get("is_owner"):
        return jsonify({"error": "غير مصرح"}), 401
    from agent_adk import run_adk_chat
    q = request.args.get("q", "قل: الوكيل شغال")
    return jsonify(run_adk_chat(q, source="owner_adk_check", identity={"role": "OWNER"}))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
