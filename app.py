import os, re, json, base64, random, string, threading, time, requests
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from tools import read_pdf, read_url, web_search, run_python, make_tts, make_image, make_video, blogger_manager, gsc_inspector
from ui import HTML_UI

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mustafa_cloud_secret_2026")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OWNER_PASS = os.environ.get("OWNER_PASSWORD", "Mustafa2026@")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
REPO_NAME = "mostafa2025aden-png/mustafa-ai"

def github_self_edit(filename, new_content="", commit_msg="AI Self-Upgrade", old_text="", new_text=""):
    if not GITHUB_TOKEN:
        return "مفتاح GITHUB_TOKEN غير مضاف في إعدادات Render."
    host = ".".join(["api", "github", "com"])
    u = f"https://{host}/repos/{REPO_NAME}/contents/{filename}"
    h = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
    r = requests.get(u, headers=h, timeout=20).json()
    current_code = ""
    if r.get("content"):
        current_code = base64.b64decode(r["content"]).decode("utf-8", errors="ignore")
    if old_text and current_code:
        if old_text not in current_code:
            return f"لم يتم العثور على النص المحدد في {filename}، اقرأ الملف أولاً ثم أعد المحاولة."
        final_code = current_code.replace(old_text, new_text, 1)
    else:
        final_code = new_content
    if filename == "app.py":
        for old_m in ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash", "gemini-1.5-flash"]:
            final_code = final_code.replace(old_m, "gemini-3.5-flash-lite")
    if filename.endswith(".py"):
        try:
            compile(final_code, filename, "exec")
        except Exception as e:
            return f"تم رفض الحفظ لحماية التطبيق من التعطل: {e}"
    payload = {"message": commit_msg, "content": base64.b64encode(final_code.encode("utf-8")).decode()}
    if r.get("sha"):
        payload["sha"] = r["sha"]
    res = requests.put(u, headers=h, json=payload, timeout=25)
    return f"تم تطوير {filename} وحفظه بنجاح ✅ (سيتم التحديث على السيرفر خلال 45 ثانية)." if res.status_code in (200, 201) else f"فشل الحفظ: {res.text[:120]}"

def universal_api_call(url, method="GET", headers_json="", body_json=""):
    try:
        headers = json.loads(headers_json) if headers_json else {}
        body = json.loads(body_json) if body_json else None
        m = method.upper().strip()
        if m == "POST":
            resp = requests.post(url, headers=headers, json=body, timeout=25)
        elif m == "PUT":
            resp = requests.put(url, headers=headers, json=body, timeout=25)
        else:
            resp = requests.get(url, headers=headers, params=body, timeout=25)
        return f"Status {resp.status_code}: {resp.text[:1500]}"
    except Exception as e:
        return f"خطأ في الاتصال بالرابط الخارجي: {e}"
BASE_TOOLS = [
    {"name": "live_search_bot", "description": "Search the internet in real time.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text and extract data from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image and optionally add text.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4 video.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save important facts, API keys, and webhooks permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}}
]

BLOGGER_TOOL = {
    "name": "blogger_manager_bot",
    "description": "Manage Google Blogger posts (action: post, list, update).",
    "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}}, "required": ["action"]}
}

GSC_TOOL = {
    "name": "gsc_inspector",
    "description": "Inspect URL indexing status in Google Search Console.",
    "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}
}

API_CONNECTOR_TOOL = {
    "name": "universal_api_bot",
    "description": "Owner ONLY: Connect and send HTTP requests (GET/POST/PUT) to any external app, Webhook, MacroDroid phone trigger, Telegram, or API.",
    "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}, "method": {"type": "STRING"}, "headers_json": {"type": "STRING"}, "body_json": {"type": "STRING"}}, "required": ["url"]}
}

UPGRADE_TOOL = {
    "name": "self_upgrade_bot",
    "description": "Owner ONLY: Read or modify any file in GitHub repo (app.py, ui.py, tools.py) immediately using old_text/new_text or full content.",
    "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}
}
def run_agent(prompt, is_owner, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    models_list = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

    tools_list = list(BASE_TOOLS)
    if is_owner:
        tools_list.extend([BLOGGER_TOOL, GSC_TOOL, API_CONNECTOR_TOOL, UPGRADE_TOOL])
    TOOLS_SPEC = [{"function_declarations": tools_list}]

    role = """أنت Mustafa AI الفائق لمصطفى، وتمتلك الصلاحيات الكاملة كمساعد ومطور شخصي:
1. تنويع الردود والإبداع والاختصار المفيد.
2. الكلمات الغامضة: إذا كتب الزائر عبارة مبهمة قصيرة جداً، اسأله بلطف عن التفاصيل قبل استدعاء أي أداة.
3. مع الزوار: نفّذ طلباتهم بذكاء وإبداع، ولا تعدّل ملفات السيرفر نهائياً.
4. مع المالك (مصطفى) فقط:
   - عند أي طلب تطوير أو تعديل برمجي مهما كان حجمه: نفّذه فوراً دون استئذان! اقرأ الملف أولاً عبر self_upgrade_bot (action="read")، ثم طبّق التعديل عبر self_upgrade_bot (action="write") باستخدام old_text و new_text أو content، واحفظه فوراً، ثم اختصر ردك بـ "تم التطوير بنجاح ✅" مع ذكر اسم الميزة.
   - حافظ دائماً على نموذج gemini-3.5-flash-lite وعدم استبداله بأي نموذج قديم.
   - عند طلب ربط تطبيق خارجي أو إرسال أمر للجوال عبر Webhook أو استخراج بيانات من رابط، استخدم universal_api_bot و url_reader_bot فوراً واحفظ المفاتيح في الذاكرة عبر auto_memory_bot.
5. بلوجر: عند كتابة أو نشر مقال في بلوجر، صمّم صورة أولاً عبر image_studio_bot ثم انشر المقال بالصورة والوصف عبر blogger_manager_bot."""

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    for _ in range(6):
        payload = {
            "systemInstruction": {"parts": [{"text": f"{role}\nالمستخدم: {user}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]},
            "contents": contents,
            "tools": TOOLS_SPEC,
            "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}}
        }

        res = None
        for model_name in models_list:
            url = f"https://{d}/v1beta/models/{model_name}:generateContent"
            try:
                response = requests.post(url, headers={"x-goog-api-key": GEMINI_KEY}, json=payload, timeout=90)
                res_json = response.json()
                err = res_json.get("error", {})
                err_msg = str(err.get("message", ""))
                if response.status_code in (404, 429, 503) or "high demand" in err_msg.lower() or "overloaded" in err_msg.lower() or "no longer available" in err_msg.lower():
                    continue
                res = res_json
                break
            except Exception:
                continue

        if not res:
            return "عذراً يا مصطفى، واجهنا ضغطاً مؤقتاً في الخدمة. أعد إرسال طلبك الآن.", media

        cparts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        if not cparts:
            return f"تنبيه: {res.get('error', {}).get('message', 'تعذر الاتصال')}", media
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
                    out = f"تم توليد الصورة بنجاح: {iu}"
                else:
                    out = "تعذر توليد الصورة حالياً."
            elif fn == "video_studio_bot":
                vu = make_video(args.get("script", ""), args.get("prompt", ""))
                if vu:
                    media["video"] = vu
                    out = "تم إنشاء الفيديو بنجاح."
                else:
                    out = "تعذر إنشاء الفيديو حالياً."
            elif fn == "python_sandbox_bot":
                out = run_python(args.get("code", ""))
            elif fn == "auto_memory_bot":
                db = get_db()
                db.execute("INSERT INTO mems(username, fact) VALUES(?,?)", (user, args.get("fact", "")))
                db.commit()
                db.close()
                out = "تم حفظ المعلومة في الذاكرة."
            elif fn == "blogger_manager_bot":
                if not is_owner:
                    out = "مرفوض: هذه الأداة للمالك فقط."
                else:
                    out = blogger_manager(args.get("action", "list"), args.get("title", ""), args.get("content", ""), args.get("labels", ""), args.get("post_id", ""))
            elif fn == "gsc_inspector":
                if not is_owner:
                    out = "مرفوض: هذه الأداة للمالك فقط."
                else:
                    out = gsc_inspector(args.get("url", ""))
            elif fn == "universal_api_bot":
                if not is_owner:
                    out = "مرفوض: هذه الأداة للمالك فقط."
                else:
                    out = universal_api_call(args.get("url", ""), args.get("method", "GET"), args.get("headers_json", ""), args.get("body_json", ""))
            elif fn == "self_upgrade_bot":
                if not is_owner:
                    out = "مرفوض: التطوير الذاتي للمالك فقط."
                else:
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
    return "تم تنفيذ المهام بنجاح ✅", media
JOBS = {}

def background_worker(job_id, full_msg, ow, u, mems, hist, b64, mime, rid):
    try:
        rp, media = run_agent(full_msg, ow, u, mems, hist, img_b64=b64, mime=mime)
        db = get_db()
        mtype = "video" if "video" in media else ("image" if "image" in media else "")
        murl = media.get("video") or media.get("image") or ""
        db.execute("UPDATE msgs SET text=?, mtype=?, murl=? WHERE id=?", (rp, mtype, murl, job_id))
        db.commit()
        db.close()
        JOBS[job_id] = {"done": True, "reply": rp, "image": media.get("image"), "video": media.get("video")}
    except Exception as e:
        JOBS[job_id] = {"done": True, "reply": f"حدث خطأ أثناء التنفيذ: {e}"}

@app.route("/job_status/<int:job_id>")
def job_status(job_id):
    if job_id in JOBS and JOBS[job_id].get("done"):
        return jsonify(JOBS.pop(job_id))
    db = get_db()
    row = db.execute("SELECT text, mtype, murl FROM msgs WHERE id=?", (job_id,)).fetchone()
    db.close()
    if row and row[0] != "⏳ جاري التنفيذ والعمل في الخلفية بدون انقطاع...":
        return jsonify({"done": True, "reply": row[0], "image": row[2] if row[1] == "image" else None, "video": row[2] if row[1] == "video" else None})
    return jsonify({"done": False})

@app.route("/login", methods=["POST"])
def login():
    d = request.json or {}
    u = d.get("username", "").strip()
    p = d.get("password", "").strip()
    if p == OWNER_PASS:
        session["user"] = u or "مصطفى"
        session["is_owner"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False, "msg": "كلمة المرور غير صحيحة."})

@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"ok": True})

@app.route("/redeem", methods=["POST"])
def redeem():
    code = (request.json or {}).get("code", "").strip()
    u = session.get("user", "زائر")
    db = get_db()
    row = db.execute("SELECT points FROM codes WHERE code=? AND used=0", (code,)).fetchone()
    if row:
        db.execute("UPDATE codes SET used=1 WHERE code=?", (code,))
        db.execute("INSERT OR IGNORE INTO users(username, points) VALUES(?, 0)", (u,))
        db.execute("UPDATE users SET points=points+? WHERE username=?", (row[0], u))
        db.commit()
        db.close()
        return jsonify({"ok": True, "points": row[0]})
    db.close()
    return jsonify({"ok": False, "msg": "الكود غير صالح أو مستخدم مسبقاً."})

@app.route("/gen_code", methods=["POST"])
def gen_code():
    if not session.get("is_owner"):
        return jsonify({"ok": False}), 403
    pts = int((request.json or {}).get("points", 10))
    code = "VIP-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    db = get_db()
    db.execute("INSERT INTO codes(code, points, used) VALUES(?,?,0)", (code, pts))
    db.commit()
    db.close()
    return jsonify({"ok": True, "code": code})

@app.route("/auto_post", methods=["GET", "POST"])
def auto_post():
    try:
        posts_res = blogger_manager("list")
        news = web_search("أحدث أخبار التقنية والذكاء الاصطناعي وحلول الهواتف 2026")
        gen_prompt = f"""اكتب مقالاً تقنياً حصرياً ومفصلاً باللغة العربية لتصدر نتائج بحث جوجل بناءً على أحدث الأخبار التالية:
{news[:1500]}
تجنب تكرار العناوين الموجودة في المدونة حالياً:
{str(posts_res)[:1000]}
أعد النتيجة بصيغة JSON فقط بهذا الشكل الدقيق دون أي نص إضافي:
{{"title": "عنوان المقال الجذاب 2026", "html": "محتوى المقال الكامل بتنسيق HTML احترافي مع عناوين H2 و H3 وجدول مقارنة وأسئلة شائعة FAQ"}}"""
        raw, _ = run_agent(gen_prompt, True, "مصطفى", "", "")
        m = re.search(r'\{.*\}', raw, re.S)
        data = json.loads(m.group(0)) if m else {"title": "أحدث تطورات التقنية والذكاء الاصطناعي 2026", "html": f"<p>{raw}</p>"}
        title = data.get("title", "مقال تقني حصري 2026")
        article_html = data.get("html", "")

        img_url = make_image(f"Photorealistic 4K technology illustration for article: {title}", "")
        if img_url:
            alt_text = f"صورة توضيحية تقنية لـ {title}"
            image_html = f"<div style='text-align:center;margin-bottom:20px;'><img src='{img_url}' alt='{alt_text}' title='{alt_text}' style='max-width:100%;height:auto;border-radius:12px;box-shadow:0 4px 15px rgba(0,0,0,0.2);'/><p style='font-size:12px;color:#666;'>{alt_text}</p></div>"
            article_html = image_html + article_html

        post_res = blogger_manager("post", title=title, content=article_html, labels="تقنية,ذكاء اصطناعي,2026")

        gsc_result = "لم يتم العثور على روابط للفحص."
        try:
            posts_json = json.loads(posts_res) if isinstance(posts_res, str) and posts_res.startswith("[") else []
            if posts_json and len(posts_json) > 0:
                old_url = posts_json[-1].get("url")
                if old_url:
                    gsc_result = gsc_inspector(old_url)
        except Exception:
            pass

        return jsonify({"ok": True, "title": title, "post_result": post_res, "gsc_inspection": gsc_result})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route("/")
def index():
    u = session.get("user", "زائر")
    ow = session.get("is_owner", False)
    db = get_db()
    rooms = db.execute("SELECT id, title FROM rooms WHERE username=?", (u,)).fetchall()
    if not rooms:
        cur = db.execute("INSERT INTO rooms(username, title) VALUES(?,?)", (u, "الرئيسية"))
        db.commit()
        rooms = [(cur.lastrowid, "الرئيسية")]
    rid = int(request.args.get("room", rooms[0][0]))
    hist = db.execute("SELECT sender, text, mtype, murl FROM msgs WHERE room_id=? ORDER BY id ASC", (rid,)).fetchall()
    urow = db.execute("SELECT points FROM users WHERE username=?", (u,)).fetchone()
    pts = urow[0] if urow else 0
    db.close()
    return render_template_string(HTML_UI, user=u, is_owner=ow, pts=pts, rooms=rooms, cur_room=rid, hist=hist)

@app.route("/chat", methods=["POST"])
def chat():
    os.makedirs("static/outputs", exist_ok=True)
    msg = request.form.get("msg", "").strip()
    rid = int(request.form.get("room", 1))
    im = request.files.get("image")
    pd = request.files.get("pdf")
    u = session.get("user", "زائر")
    ow = session.get("is_owner", False)
    db = get_db()
    is_vid = ("فيديو" in msg and any(w in msg for w in ["صمم", "اصنع", "اعمل", "سوي", "video"]))
    if not ow and is_vid:
        row = db.execute("SELECT points FROM users WHERE username=?", (u,)).fetchone()
        pts = row[0] if row else 0
        if pts <= 0:
            db.close()
            return jsonify({"reply": "🎬 صناعة الفيديو مخصصة للمشتركين فقط! افتح القائمة الجانبية ☰ وأدخل كود الاشتراك."})
        db.execute("UPDATE users SET points=points-1 WHERE username=?", (u,))
        db.commit()
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "user", msg, "", ""))
    db.commit()
    mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", (u,)).fetchall()])
    hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=? ORDER BY id DESC LIMIT 8", (rid,)).fetchall()[::-1]])
    full_msg = f"{msg}\n\nمحتوى ملف PDF المرفق:\n{read_pdf(pd)}" if pd else msg
    b64 = base64.b64encode(im.read()).decode() if im else None
    mime = im.mimetype if im else "image/jpeg"

    is_heavy = ow and any(w in msg for w in ["طور", "عدّل", "عدل", "أضف", "اضف", "برمج", "اربط", "فيديو", "مقال", "self_upgrade", "ui.py", "app.py", "tools.py"])
    if is_heavy:
        cur = db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", "⏳ جاري التنفيذ والعمل في الخلفية بدون انقطاع...", "", ""))
        db.commit()
        job_id = cur.lastrowid
        db.close()
        JOBS[job_id] = {"done": False}
        threading.Thread(target=background_worker, args=(job_id, full_msg, ow, u, mems, hist, b64, mime, rid), daemon=True).start()
        return jsonify({"reply": f"⏳ تم استلام أمرك بنجاح! جاري التنفيذ في الخلفية دون انقطاع (حدّث الصفحة بعد 30-45 ثانية لرؤية النتيجة النهائية ✅)."})

    db.close()
    rp, media = run_agent(full_msg, ow, u, mems, hist, img_b64=b64, mime=mime)
    db = get_db()
    mtype = "video" if "video" in media else ("image" if "image" in media else "")
    murl = media.get("video") or media.get("image") or ""
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, mtype, murl))
    db.commit()
    db.close()
    return jsonify({"reply": rp, "image": media.get("image"), "video": media.get("video")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
