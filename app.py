import os, re, json, base64, random, string, threading, requests, datetime, traceback
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from tools import read_pdf, read_url, web_search, run_python, make_tts, make_image, make_video, blogger_manager, gsc_inspector, check_duplicate_or_irrelevant, get_old_posts_links

try:
    from ui import HTML_UI
except Exception:
    HTML_UI = "<!DOCTYPE html><html dir='rtl'><body style='background:#0f172a;color:#fff;font-family:sans-serif;padding:20px'><h2>Mustafa AI</h2><p>حدث خطأ بسيط في واجهة ui.py، أصلحه الآن من الدردشة.</p></body></html>"

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mustafa_cloud_secret_2026")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
REPO_NAME = "mostafa2025aden-png/mustafa-ai"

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
    if old_text and current_code:
        if old_text not in current_code:
            return f"النص غير مطابق في {filename}، اقرأ الملف أولاً."
        final_code = current_code.replace(old_text, new_text, 1)
    else:
        final_code = new_content
    if filename == "ui.py":
        if not final_code.startswith('HTML_UI = r"""') or not final_code.strip().endswith('</html>"""') or len(final_code) < 4000:
            return "تم رفض الحفظ لحماية الواجهة من التلف"
    if filename.endswith(".py"):
        try:
            compile(final_code, filename, "exec")
        except Exception as e:
            return f"تم رفض الحفظ لوجود خطأ برمجي: {e}"
    payload = {"message": commit_msg, "content": base64.b64encode(final_code.encode("utf-8")).decode()}
    if r.get("sha"):
        payload["sha"] = r["sha"]
    res = requests.put(u, headers=h, json=payload, timeout=25)
    return f"تم تطوير {filename} وحفظه في GitHub بنجاح ✅ (Commit SHA: {res.json().get('commit', {}).get('sha', 'unknown')})" if res.status_code in (200, 201) else f"فشل: {res.text[:120]}"

ALL_TOOLS = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4 video.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save facts permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}},
    {"name": "blogger_manager_bot", "description": "Manage Google Blogger posts.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "gsc_inspector", "description": "Inspect URL indexing in Google Search Console.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "page_url": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_upgrade_bot", "description": "Read or modify any file in GitHub repo (app.py, ui.py, tools.py) immediately.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}}
]}]

def run_agent(prompt, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    role = """أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر والخبير الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com)، والمدير التنفيذي وخبير السيو الشامل للمدونة.

قواعد الأسلوب والتحرير البشري المباشر (تحديث 2026):
1. اكتب بأسلوب بشري عملي مباشر في أول 3 أسطر تماماً، مع منع العبارات الآلية المكررة تماماً مثل: (يشهد عالم التقنية، في هذا السياق، في الختام، مميزات وعيوب).
2. صمم المقالات ونسقها داخل تصميم HTML داكن فاخر ومتجاوب باستخدام الألوان الاحترافية (#0f172a و #1e293b و #22c55e).
3. يجب أن تتضمن المقالات حصرياً:
   - صندوق 📌 "الزبدة / الخلاصة السريعة" في البداية مع الحل المباشر.
   - قسم أسئلة شائعة (3 أسئلة رئيسية دقيقة ومباشرة).
   - قائمة تحقق تفاعلية `<details>` و `<summary>` للخطوات العملية.
   - دمج 2 إلى 3 روابط داخلية حقيقية ومستخرجة من `Old_Posts` داخل المقال في قسم "شروحات هامة قد تهمك".
4. صور المقالات: خالية تماماً من الأشخاص ومطابقة للتصنيف تماماً مع وسم `alt` عربي دقيق."""

    old_links_list = get_old_posts_links()
    old_links_text = "\n".join(old_links_list[:5]) if old_links_list else "لا توجد روابط سابقة مسجلة حالياً."

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    for _ in range(6):
        payload = {
            "systemInstruction": {"parts": [{"text": f"{role}\nالروابط الداخلية المتاحة من Old_Posts:\n{old_links_text}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]},
            "contents": contents,
            "tools": ALL_TOOLS,
            "toolConfig": {
                "functionCallingConfig": {"mode": "AUTO"},
                "google_search": {}
            }
        }
        res = None
        for model_name in ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]:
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
                out = gsc_inspector(args.get("action", "inspect"), args.get("page_url", ""))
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
            prompt_gold = """
تعليمات إجبارية وصارمة جداً لتحديث أسعار الذهب (mode == gold):
1. استدعِ live_search_bot بالكلمات الدقيقة التالية حصرياً لجمع الأرقام الحقيقية:
   - live_search_bot(query="اسعار الذهب اليوم في اليمن المشهد اليمني")
   - live_search_bot(query="اسعار الذهب اليوم في عدن وصنعاء كريتر سكاي")
   - live_search_bot(query="سعر اونصة الذهب اليوم بالدولار")
2. يُمنع منعاً باتاً كتابة عبارات آلية مكررة. اكتب بأسلوب بشري عملي مباشر في أول 3 أسطر.
3. استخدم تصميم HTML داكن (#0f172a و #1e293b و #22c55e) مع جدول أسعار دقيق وصندوق "الزبدة" وقائمة تحقق `<details>` لخطوات الشراء الآمن، ودمج 2 إلى 3 روابط من Old_Posts.
4. صمم صورة احترافية بدون أشخاص عبر image_studio_bot وتأكد من عمل الفهرسة عبر gsc_inspector.
"""
            rp, _ = run_agent(prompt_gold, "مصطفى", "", "")
            send_notify(f"📌 <b>تم إنجاز تحديث أسعار الذهب بنجاح!</b>\n\n{rp[:500]}")
        else:
            prompt_tech = """
أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com).
قم بإنشاء ونشر مقال تقني عالي القيمة وفق دستور مصطفى الاحترافي لعام 2026 مع الالتزام التام بقواعد التحرير البشري المباشر ومنع الأخبار الأمريكية أو الألعاب، وتضمين روابط من Old_Posts وأسئلة شائعة (3 أسئلة) وقائمة تحقق `<details>`، وفهرسة فورية عبر gsc_inspector.
"""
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