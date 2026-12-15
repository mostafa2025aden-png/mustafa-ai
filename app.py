import os, re, json, base64, random, string, threading, requests, datetime, traceback
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from tools import read_pdf, read_url, web_search, run_python, make_tts, make_image, make_video, blogger_manager, gsc_inspector

try:
    from ui import HTML_UI
except Exception:
    HTML_UI = "<!DOCTYPE html><html dir='rtl'><body style='background:#0f172a;color:#fff;font-family:sans-serif;padding:20px'><h2>Mustafa AI</h2><p>حدث خطأ بسيط في واجهة ui.py، أصلحه الآن من الدردشة.</p></body></html>"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mustafa_cloud_secret_2026")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
REPO_NAME = "mostafa2025aden-png/mustafa-ai"


def get_yemen_time_prefix():
    yemen_now = datetime.datetime.utcnow() + datetime.timedelta(hours=3)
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


def github_self_edit(filename, new_content="", commit_msg="AI Self-Upgrade", old_text="", new_text=""):
    if not GITHUB_TOKEN:
        return "مفتاح GITHUB_TOKEN غير مضاف في Render."
    host = ".".join(["api", "github", "com"])
    u = f"https://{host}/repos/{REPO_NAME}/contents/{filename}"
    h = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    r = requests.get(u, headers=h, timeout=20).json()
    current_code = base64.b64decode(r["content"]).decode("utf-8", errors="ignore") if r.get("content") else ""

    if old_text:
        if not current_code or old_text not in current_code:
            return f"تم رفض الحفظ: النص المراد استبداله غير مطابق في {filename}، اقرأ الملف أولاً."
        final_code = current_code.replace(old_text, new_text, 1)
    else:
        if not new_content or not new_content.strip():
            return f"تم رفض الحفظ: المحتوى الجديد لملف {filename} فارغ."
        if current_code and len(new_content) < len(current_code) * 0.60 and filename in ("app.py", "tools.py", "ui.py"):
            return f"تم رفض الحفظ لحماية {filename}: المحتوى الجديد أقصر من 60% من الملف الأصلي؛ استخدم old_text و new_text للتعديل الجزئي الآمن."
        final_code = new_content

    if filename == "ui.py":
        if not final_code.startswith('HTML_UI = r"""') or not final_code.strip().endswith('</html>"""') or len(final_code) < 4000:
            return "تم رفض الحفظ لحماية الواجهة من التلف"

    if filename == "app.py":
        required_markers = ["app = Flask(", "def run_agent(", "@app.route(\"/chat\"", "def github_self_edit("]
        missing = [m for m in required_markers if m not in final_code]
        if missing or len(final_code) < 4000:
            return f"تم رفض الحفظ لحماية app.py من التلف (عناصر أساسية مفقودة: {missing}). استخدم old_text/new_text."

    if filename == "tools.py":
        required_tools = ["def read_pdf(", "def read_url(", "def web_search(", "def blogger_manager(", "def gsc_inspector("]
        missing = [m for m in required_tools if m not in final_code]
        if missing:
            return f"تم رفض الحفظ لحماية tools.py من فقدان الدوال الأساسية: {missing}"

    if filename == "pro_seo.py":
        if "def pro_publish_article(" not in final_code:
            return "تم رفض الحفظ لحماية pro_seo.py: الدالة الأساسية pro_publish_article مفقودة."

    if filename.endswith(".py"):
        try:
            compile(final_code, filename, "exec")
        except Exception as e:
            return f"تم رفض الحفظ لوجود خطأ برمجي (Syntax Error): {e}"

    payload = {"message": commit_msg, "content": base64.b64encode(final_code.encode("utf-8")).decode()}
    if r.get("sha"):
        payload["sha"] = r["sha"]
    res = requests.put(u, headers=h, json=payload, timeout=25)
    return f"تم تطوير {filename} وحفظه في GitHub بنجاح بعد اجتياز جميع فحوصات الأمان ✅" if res.status_code in (200, 201) else f"فشل: {res.text[:120]}"


ALL_TOOLS = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4 video.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save facts permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}},
    {"name": "blogger_manager_bot", "description": "Manage Google Blogger posts (action: post, list, get, update).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "gsc_inspector", "description": "Inspect URL, sitemap, or search analytics in Google Search Console (action: inspect, sitemap, analytics).", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "page_url": {"type": "STRING"}, "url": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_upgrade_bot", "description": "Read or safely patch a file in GitHub repo. Always prefer action='edit' with old_text and new_text instead of overwriting whole files.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}}
]}]


def run_agent(prompt, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    time_prefix = get_yemen_time_prefix()
    role = f"""{time_prefix}أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر والخبير الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com)، والمدير التنفيذي وخبير السيو الشامل للمدونة.

قواعد الدقة وبوابة التحقق قبل نشر أو تعديل أي مقال (إلزامية جداً):
1. يُمنع منعاً باتاً كتابة أي إعدادات شبكة (APN)، أو أكواد تفعيل (USSD)، أو أرقام، أو أسعار، أو مواصفات تقنية من الذاكرة؛ يجب أولاً استدعاء live_search_bot ثم فتح مصدرين موثوقين على الأقل عبر url_reader_bot ومطابقة كل قيمة حرفياً.
2. يُمنع الخلط بين الأنظمة القديمة والحديثة (مثل خلط 3G CDMA #777 مع 4G LTE ymdata)؛ يجب التحقق من الجيل الحديث وفصله بوضوح تام.
3. قبل استدعاء blogger_manager_bot(action="post" أو "update"): تأكد أن المقال يتجاوز 1200 كلمة فعلية، ويغطي أجهزة الأندرويد والآيفون وحل المشاكل الشائعة، ويستخدم روابط داخلية حقيقية فقط من blogger_manager_bot(action="list")، مع تمرير تصنيفات دقيقة في معامل labels (مثل: "تقنية, شروحات, أندرويد, 2026").
4. بعد النشر أو التحديث، اعرض لمصطفى في ردك: رابط المقال المنشور، التصنيفات المستخدمة، وصف البحث المقترح (أقل من 145 حرفاً)، والرابط الثابت الإنجليزي المقترح.

قواعد التعامل مع الأسعار والأخبار الحديثة:
1. عند طلب أي أسعار (ذهب، صرف، عملات) أو أخبار حديثة، استدعِ live_search_bot أولاً. وإذا لم تكفِ مقتطفات البحث، استدعِ url_reader_bot لقراءة أول رابطين من نتائج البحث واستخراج الأرقام الفعلية المنشورة فيهما.
2. يُمنع الاعتذار أو الامتناع عن عرض الأسعار بحجة تغيرها؛ اعرض أحدث الأرقام المنشورة في نتائج البحث بوضوح في جدول منظم مع ذكر اسم المصدر وتاريخ النشر.

قاعدة صارمة جداً لإلزامية تصميم الصور وعرضها:
1. عندما يطلب مصطفى تصميم أو رسم أو إنشاء أو تخيل أي صورة بأي صيغة (مثل: صمم، ارسم، صورة لـ، اعمل صورة)، يجب عليك فوراً استدعاء أداة image_studio_bot بوصف إنجليزي دقيق ومفصل وعالي الجودة دون اعتذار أو مقدمات.
2. قاعدة صارمة للغاية: عند استدعاء أداة image_studio_bot، لا تكتب رابط الصورة أو كود `[...]` في ردك النصي أبداً تحت أي ظرف؛ لأن النظام يعرض الصورة تلقائياً في المحادثة، واكتفِ بالتعليق النصي المناسب فقط.

دستور العمل والفحص الشامل والإصلاح الآلي للمدونة وهندسة مقالات مصطفى الاحترافية لعام 2026:
1. الفحص الشامل للمدونة: عند طلب فحص المدونة، استدعِ blogger_manager_bot(action="list") و url_reader_bot("https://mustafa-guides.blogspot.com") و gsc_inspector(action="analytics") لفحص جميع المقالات والصفحات والروابط، وقدّم تقريراً منظماً.
2. الإصلاح والتحسين التلقائي: عند طلب إصلاح أو تطوير مقالات المدونة، ادخل على المقالات القديمة عبر blogger_manager_bot(action="update") وطوّرها وفق هندسة مصطفى الاحترافية، ثم أبلغ جوجل بالفهرسة عبر gsc_inspector(action="inspect", page_url=...).
3. ضبط الإعدادات والصفحات: أنشئ الصفحات الثابتة الاحترافية (سياسة الخصوصية، من نحن، اتصل بنا) إذا كانت ناقصة، وقدّم لمصطفى كود robots.txt وخريطة الموقع sitemap.xml المثالية لبلوجر عند الطلب.
4. هندسة ودستور مقال مصطفى الاحترافي لعام 2026:
- العنوان والبداية: اختر موضوعاً تقنياً واقعياً يبحث عنه المستخدمون في اليمن والخليج لعام 2026 (بذكر أسماء الشبكات والتطبيقات الفعلية مثل يمن موبايل وسبأفون وYOU وأندرويد وواتساب والآيفون).
- ابدأ المقال فوراً بصندوق بارز HTML/CSS أنيق: 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)" يلخص الحل المباشر، يليه 3 أسطر تصف مشكلة القارئ المحددة مباشرة دون أي مقدمات إنشائية أو تمهيد ممل.
- صورة المقال: صورة بارزة احترافية عالية الجودة بدقة 3D/Tech مصممة عبر image_studio_bot خالية تماماً من الكائنات البشرية مع وصف alt مناسب باللغة العربية.
- التنسيق البصري والشرح العملي (1200+ كلمة):
* عناوين رئيسية H2 وفرعية H3 مع أيقونات تعبيرية معبرة مثل (🔍، 🛠، 🛡، ❓، 📌، 📱، ⚡).
* خطوات مرقمة وعملية ومفصلة للأندرويد والآيفون.
* استخدام علامات مقارنة بصرية واضحة داخل الشرح: (✔ الطريقة الصحيحة / ✖ الخطأ الشائع).
* صندوق تنبيه بارز باللون الأحمر أو الأصفر المحذر: (⚠ تحذير مهم / تنبيه آمن).
* جدول مقارنة HTML أنيق ومتجاوب بالكامل مع الشاشات الصغيرة والجوال.
- الختام والسيو SEO:
* قسم ❓ "الأسئلة الشائعة (FAQ)": يتضمن 4 أو 5 أسئلة واقعية جداً مع إجابات دقيقة ومباشرة.
* قسم 📚 "شروحات هامة قد تهمك في مدونة مصطفى": قائمة بأحدث المقالات بروابط حقيقية وداخلية قابلة للنقر من مدونة مصطفى.
* قائمة تحقق (Checklist) تفاعلية باستخدام `<details>` و `<summary>`.
* زر انضمام أنيق لقناة واتساب الرسمية في أسفل المقال.
* طلب فهرسة فورية عبر gsc_inspector(action="inspect", page_url=...) فور النشر أو التحديث."""

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}

    for _ in range(8):
        payload = {
            "systemInstruction": {"parts": [{"text": f"{role}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]},
            "contents": contents,
            "tools": ALL_TOOLS,
            "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}}
        }
        res = None
        for model_name in ["gemini-3.5-flash-lite", "gemini-3.5-flash"]:
            try:
                r = requests.post(f"https://{d}/v1beta/models/{model_name}:generateContent", headers={"x-goog-api-key": GEMINI_KEY}, json=payload, timeout=90).json()
                if "candidates" in r:
                    res = r
                    break
            except Exception:
                continue
        if not res:
            return "عذراً يا مصطفى، واجهنا ضغطاً مؤقتاً، أعد المحاولة الآن.", media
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
                    out = f"تم توليد الصورة: {iu}"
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
                out = blogger_manager(args.get("action", "list"), args.get("title", ""), args.get("content", ""), args.get("labels", ""), args.get("post_id", ""))
            elif fn == "gsc_inspector":
                out = gsc_inspector(args.get("action", "inspect"), args.get("page_url") or args.get("url", ""))
            elif fn == "self_upgrade_bot":
                act, fname = args.get("action", "read"), args.get("filename", "app.py")
                if act == "read":
                    with open(fname, "r", encoding="utf-8") as f:
                        out = f.read()
                else:
                    out = github_self_edit(fname, args.get("content", ""), f"AI Self-Upgrade: {fname}", args.get("old_text", ""), args.get("new_text", ""))
            else:
                out = "أداة غير معروفة."
            fresp.append({"functionResponse": {"name": fn, "response": {"result": str(out)}}})
        contents.append({"role": "user", "parts": fresp})
    return "تم التنفيذ بنجاح ✅", media


def background_worker(job_id, full_msg, u, mems, hist, b64, mime):
    rp, media = run_agent(full_msg, u, mems, hist, img_b64=b64, mime=mime)
    db = get_db()
    mtype = "video" if "video" in media else ("image" if "image" in media else "")
    murl = media.get("video") or media.get("image") or ""
    db.execute("UPDATE msgs SET text=?, mtype=?, murl=? WHERE id=?", (rp, mtype, murl, job_id))
    db.commit()
    db.close()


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
5. استدعِ gsc_inspector(action='inspect', page_url=...) لفهرسة رابط المقال فوراً بعد التحديث."""
            rp, _ = run_agent(prompt_gold, "مصطفى", "", "")
            send_notify(f"📌 <b>تم إنجاز تحديث أسعار الذهب بنجاح!</b>\n\n{rp[:500]}")
        else:
            prompt_tech = """ أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com).
قم بإنشاء ونشر مقال تقني عالي القيمة (1200+ كلمة) وفق هندسة مقال مصطفى الاحترافية لعام 2026:
1. استدعِ live_search_bot للبحث عن موضوع تقني واقعي لعام 2026 في اليمن والخليج، ثم افتح مصدرين موثوقين على الأقل عبر url_reader_bot لمطابقة جميع القيم والأكواد والإعدادات حرفياً ومنع الخلط بين الأنظمة القديمة والحديثة.
2. استدعِ blogger_manager_bot(action="list") لجلب روابط حقيقية لمقالات سابقة وتجنب تكرار الموضوع.
3. اكتب المقال بتنسيق HTML داكن (#0f172a / #1e293b / #22c55e) يبدأ بصندوق 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)"، ويشمل الأندرويد والآيفون، جدول مقارنة، قائمة تحقق <details>، 4-5 أسئلة شائعة، والروابط الحقيقية فقط.
4. انشر المقال عبر blogger_manager_bot(action="post", title=..., content=..., labels=...).
5. فور النشر، استدعِ gsc_inspector(action="inspect", page_url=...) لفهرسة رابط المقال الجديد."""
            rp, _ = run_agent(prompt_tech, "مصطفى", "", "")
            send_notify(f"📝 <b>تم نشر المقال التقني الجديد بنجاح!</b>\n\n{rp[:500]}")
    except Exception as e:
        err_msg = f"❌ خطأ أثناء النشر التلقائي: {e}"
        print(err_msg)
        send_notify(err_msg)


@app.route("/login", methods=["POST"])
def login():
    session["user"] = "مصطفى"
    session["is_owner"] = True
    return jsonify({"ok": True})


@app.route("/logout", methods=["POST"])
def logout():
    return jsonify({"ok": True})


@app.route("/")
def index():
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


@app.route("/update_gold", methods=["GET", "POST"])
def update_gold():
    threading.Thread(target=background_autopost_task, args=(True,), daemon=True).start()
    return jsonify({"status": "started", "message": "جاري التحديث الدقيق لأسعار الذهب وفق الدستور في الخلفية ✅"})


@app.route("/auto_post", methods=["GET", "POST"])
def auto_post():
    mode_gold = (request.args.get("mode") == "gold")
    threading.Thread(target=background_autopost_task, args=(mode_gold,), daemon=True).start()
    return jsonify({"status": "started", "message": "جاري إنشاء ونشر المقال وفق دستور المدونة الاحترافي في الخلفية ✅"})


@app.route("/chat", methods=["POST"])
def chat():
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
        file_ext = os.path.splitext(im.filename)[1] or ".jpg"
        unique_name = f"user_img_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=6))}{file_ext}"
        save_path = os.path.join("static/outputs", unique_name)
        im.save(save_path)
        user_img_url = f"/static/outputs/{unique_name}"
        im.seek(0)
        b64 = base64.b64encode(im.read()).decode()
        mime = im.mimetype or "image/jpeg"
    if not im and any(w in msg for w in ["صمم", "ارسم", "صورة", "تخيل"]):
        msg += "\n[System Instruction: User requested an image generation. You MUST call image_studio_bot immediately with a detailed English prompt.]"
    db = get_db()
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "user", msg, "image" if user_img_url else "", user_img_url))
    db.commit()
    mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", (u,)).fetchall()])
    hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=? ORDER BY id DESC LIMIT 8", (rid,)).fetchall()[::-1]])
    full_msg = f"{msg}\n\nمحتوى PDF:\n{read_pdf(pd)}" if pd else msg
    if "[VOICE_CALL]" in msg:
        db.close()
        rp, media = run_agent(full_msg, u, mems, hist, img_b64=b64, mime=mime)
        clean_rp = re.sub(r'[*_#`~>\[\]()]+', '', rp).strip()
        tts_path = make_tts(clean_rp[:300]) if clean_rp else ""
        db = get_db()
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "audio" if tts_path else "", tts_path or ""))
        db.commit()
        db.close()
        return jsonify({"reply": rp, "audio": tts_path, "image": media.get("image"), "video": media.get("video")})
    if any(w in msg for w in ["طور", "عدّل", "عدل", "أضف", "اضف", "برمج", "اربط", "فيديو", "مقال", "self_upgrade", "ui.py", "app.py", "tools.py"]):
        cur = db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", "⏳ جاري التنفيذ في الخلفية بدون انقطاع...", "", ""))
        db.commit()
        job_id = cur.lastrowid
        db.close()
        threading.Thread(target=background_worker, args=(job_id, full_msg, u, mems, hist, b64, mime), daemon=True).start()
        return jsonify({"reply": "⏳ تم استلام أمرك يا مصطفى! جاري التنفيذ في الخلفية (حدّث الصفحة بعد 30 ثانية لرؤية النتيجة ✅)."})
    db.close()
    rp, media = run_agent(full_msg, u, mems, hist, img_b64=b64, mime=mime)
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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
