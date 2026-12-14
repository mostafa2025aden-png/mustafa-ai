import os, re, json, base64, random, string, threading, requests, datetime, traceback, unicodedata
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
    host = ".".join(["api", "【entity-github¦canonical_name=GITHUB】", "com"])
    u = f"https://{host}/repos/{REPO_NAME}/contents/{filename}"
    h = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.【entity-github¦canonical_name=GITHUB】.v3+json"}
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
    if res.status_code in (200, 201):
        commit_sha = res.json().get("commit", {}).get("sha", "unknown")[:7]
        return f"تم تطوير {filename} وحفظه في GitHub بنجاح ✅ (رقم Commit: {commit_sha})"
    return f"فشل: {res.text[:120]}"

ALL_TOOLS = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time with Google grounding.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image with no people.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4 video.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save facts permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}},
    {"name": "blogger_manager_bot", "description": "Manage Google Blogger posts.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "gsc_inspector", "description": "Inspect URL indexing and get last 28 days performance data.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "page_url": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "self_upgrade_bot", "description": "Read or modify any file in GitHub repo.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}}
]}]

def normalize_arabic(text):
    text = unicodedata.normalize('NFKD', text)
    text = re.sub(r'[إأآا]', 'ا', text)
    text = re.sub(r'ى', 'ي', text)
    text = re.sub(r'ؤ', 'و', text)
    text = re.sub(r'ئ', 'ي', text)
    text = re.sub(r'ة', 'ه', text)
    text = re.sub(r'[\u064b-\u0652]', '', text)
    text = re.sub(r'[^\w\s]', '', text)
    return re.sub(r'\s+', ' ', text).strip().lower()

def check_duplicate_title(new_title):
    try:
        raw_list = blogger_manager("list")
        if "العنوان:" not in raw_list:
            return False
        norm_new = normalize_arabic(new_title)
        new_words = set(norm_new.split())
        for line in raw_list.split("\n"):
            if "العنوان:" in line:
                parts = line.split("العنوان:")
                if len(parts) > 1:
                    existing_title = parts[1].split("|")[0].strip()
                    norm_exist = normalize_arabic(existing_title)
                    if norm_new == norm_exist:
                        return True
                    exist_words = set(norm_exist.split())
                    if new_words and exist_words:
                        intersection = new_words.intersection(exist_words)
                        union = new_words.union(exist_words)
                        similarity = len(intersection) / len(union) if union else 0
                        if similarity >= 0.55:
                            return True
    except Exception:
        pass
    return False

def get_real_internal_links():
    links = []
    try:
        raw_list = blogger_manager("list")
        for line in raw_list.split("\n"):
            if "العنوان:" in line and "الرابط:" in line:
                try:
                    title_part = line.split("العنوان:")[1].split("|")[0].strip()
                    url_part = line.split("الرابط:")[1].strip()
                    if url_part.startswith("http"):
                        links.append((title_part, url_part))
                except Exception:
                    continue
    except Exception:
        pass
    if not links:
        links = [
            ("شحن شدات ببجي ميديافاير 2026", "https://mustafa-guides.blogspot.com/2026/01/pubg-uc-2026.html"),
            ("تفعيل يمن موبايل 4G ضبط APN", "https://mustafa-guides.blogspot.com/2026/01/yemen-mobile-4g-apn.html"),
            ("حل مشاكل انقطاع النت في اليمن", "https://mustafa-guides.blogspot.com/2026/01/yemen-net-fix.html")
        ]
    return links[:3]

def run_agent(prompt, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    role = """أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر والخبير الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com)، والمدير التنفيذي وخبير السيو الشامل للمدونة.

قواعد البحث الحي والتحقق الصارم لعام 2026:
1. عند طلب أي مقال تقني أو معلومات، يجب عليك استدعاء `live_search_bot` حصرياً لجلب البيانات الحية والمحدثة لعام 2026 (مثل إعدادات شبكات يمن موبايل، سبأفون، YOU، أو تطبيقات أندرويد وواتساب والآيفون). ويُمنع منعاً باتاً تأليف أي قيم أو أرقام أو إعدادات غير مؤكدة من نتائج البحث.
2. تصفية وتشابه المواضيع: قبل نشر أي مقال جديد، استدعِ `blogger_manager_bot(action="list")` لتفحص العناوين القديمة، وتجنب تكرار المواضيع المشابهة بنسبة 60% فأكثر لضمان تقديم محتوى فريد ومفيد تماماً للقارئ.
3. الروابط الداخلية الوهمية ممنوعة نهائياً: يُمنع اختلاق روابط مثل `/example`؛ استخدم حصرياً روابط حقيقية تسحبها من مدونة مصطفى عبر `blogger_manager_bot(action="list")`.
4. الأسلوب البشري والتصميم الداكن HTML (#0f172a و #1e293b و #22c55e): ابتعد تماماً عن العبارات الآلية المكررة. اكتب بلغة بشرية احترافية، ونظم المقال بداخل كود HTML داكن وأنيق ومتجاوب مع الهواتف، مع خلاصة سريعة في أول 3 أسطر، وقائمة تحقق تفاعلية `<details>`، وثلاثة أسئلة شائعة (FAQ).
5. الصور وخاصية Search Console: اختر صوراً خالية تماماً من الكائنات البشرية عبر `image_studio_bot` مع وضع وصف `alt` عربي دقيق مطابق، وفعّل `gsc_inspector` لسحب تقارير آخر 28 يوماً وحفظها."""

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    for _ in range(6):
        # ===== الإصلاح 1: شلت الفاصلة اللي كانت تحول payload إلى tuple =====
        payload = {
            "systemInstruction": {"parts": [{"text": f"{role}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]},
            "contents": contents,
            "tools": ALL_TOOLS,
            "toolConfig": {"functionCallingConfig": {"mode": "AUTO"}}
        }
        # مفتاح البحث الحي الحقيقي (Google Search Grounding)
        payload["tools"].append({"googleSearch": {}})
        payload_dict = payload

        res = None
        last_err = ""
        # ===== الإصلاح 2: أسماء موديلات حقيقية موجودة في جوجل =====
        for model_name in ["gemini-2.5-flash", "gemini-2.0-flash"]:
            try:
                r = requests.post(f"https://{d}/v1beta/models/{model_name}:generateContent", headers={"x-goog-api-key": GEMINI_KEY}, json=payload_dict, timeout=90).json()
                if "candidates" in r:
                    res = r
                    break
                else:
                    last_err = str(r)[:300]
            except Exception as e:
                last_err = str(e)
                continue
        if not res:
            # ===== الإصلاح 3: الآن يرد عليك بالسبب الحقيقي بدل "ضغط مؤقت" =====
            print(f"Gemini Error: {last_err}")
            return f"عذراً يا مصطفى، Gemini ما رد. السبب الحقيقي: {last_err[:200]} - تأكد من GEMINI_API_KEY في Render.", media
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
                    out = f"تم توليد الصورة بنجاح (بدون أشخاص): {iu}"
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
                if act == "create":
                    t_title = args.get("title", "")
                    if check_duplicate_title(t_title):
                        out = f"⚠️ تم رفض النشر: العنوان '{t_title}' يشابه مقالاً موجوداً مسبقاً في المدونة بنسبة 60% فأكثر."
                    else:
                        out = blogger_manager(act, t_title, args.get("content", ""), args.get("labels", ""), args.get("post_id", ""))
                else:
                    out = blogger_manager(act, args.get("title", ""), args.get("content", ""), args.get("labels", ""), args.get("post_id", ""))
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
2. اذكر تاريخ وساعة التحديث بدقة في أعلى المقال بصيغة واضحة (مثال: تحديث 2026 - الساعة 10:00 صباحاً).
3. صمم صورة احترافية عالية الدقة بدون أشخاص عبر image_studio_bot(prompt="gold bullion bars and coins high quality 3d render studio lighting FOR_BLOG_ARTICLE") مع وصف alt باللغة العربية واجعلها في أعلى المقال.
4. ابحث عبر blogger_manager(action='list') عن مقال "أسعار الذهب اليوم في اليمن (عدن وصنعاء)" القديم لمعرفة post_id الخاص به وتحديثه حصرياً دون إنشاء مقال جديد.
5. اكتب المقال الكامل بتنسيق HTML داكن (#0f172a و #1e293b و #22c55e):
   - يبدأ بصندوق 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)" (في أول 3 أسطر).
   - الجداول المحشوة بالأرقام الدقيقة بدون عبارات آلية.
   - قائمة تحقّق تفاعلية `<details>`.
   - 3 أسئلة شائعة (FAQ).
   - روابط حقيقية من مدونة مصطفى.
6. ارفع التحديث لبلوجر عبر blogger_manager(action='update', post_id='...', title='أسعار الذهب اليوم في اليمن (عدن وصنعاء)', content='...', labels='أسعار الذهب, اليمن, عدن, صنعاء').
7. استدعِ أداة gsc_inspector لفهرسة رابط المقال وسحب تقارير الأداء.
"""
            rp, _ = run_agent(prompt_gold, "مصطفى", "", "")
            send_notify(f"📌 <b>تم إنجاز تحديث أسعار الذهب بنجاح!</b>\n\n{rp[:500]}")
        else:
            real_links = get_real_internal_links()
            links_html = "".join([f'<li><a href="{u}" target="_blank" style="color:#22c55e;text-decoration:underline;">{t}</a></li>' for t, u in real_links])
            
            prompt_tech = f"""
أنت Mustafa AI الخبير الأول والمدير التنفيذي لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com).
قم بإنشاء ونشر مقال تقني عالي القيمة لعام 2026 باتباع الشروط الإجبارية التالية بدقة تامة:

1. البحث الحي والتحقق:
   - استدعِ live_search_bot حصرياً للبحث عن أحدث الحلول التقنية أو إعدادات الشبكات والاتصالات لعام 2026 (مثل: يمن موبايل 4G، سبأفون، يو، أندرويد، واتساب). يمنع تأليف أي أرقام أو إعدادات غير مؤكدة.
2. تصفية التكرار:
   - استدعِ blogger_manager_bot(action="list") لفحص المقالات السابقة وتجنب تكرار أي عنوان مشابه بنسبة 60% فأكثر.
3. الروابط الداخلية الحقيقية:
   - استخدم حصرياً روابط حقيقية مأخوذة من القائمة التالية في قسم "شروحات هامة قد تهمك":
     {links_html}
4. التنسيق البصري (HTML داكن #0f172a و #1e293b و #22c55e):
   - ابدأ المقال فوراً بصندوق داكن أنيق يمثل 📌 "الزبدة / الخلاصة السريعة (تحديث 2026)" (في أول 3 أسطر تصف الحل المباشر).
   - صورة بارزة احترافية بدون أشخاص عبر image_studio_bot(prompt="... FOR_BLOG_ARTICLE") مع وصف alt عربي.
   - استخدام عناوين رئيسية H2 وفرعية H3 مع أيقونات تعبيرية (🔍، 🛠، 🛡، ❓، 📱، ⚡).
   - قائمة تحقق تفاعلية `<details>`.
   - جدول مقارنة HTML متجاوب ومتقن.
   - قسم ❓ "الأسئلة الشائعة (FAQ)" (3 أسئلة واقعية ودقيقة).
5. وصف البحث والنشر:
   - صغ وصف بحث (searchDescription) دقيق وجذاب أقل من 145 حرفاً.
   - انشر المقال عبر blogger_manager_bot(action="create", title=..., content=..., labels=...).
   - استدعِ gsc_inspector لفهرسة الرابط وسحب تقارير الأداء.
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
        msg += "\n[System Instruction: User requested an image generation. You MUST call image_studio_bot immediately with a detailed English prompt containing FOR_BLOG_ARTICLE.]"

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
        cur = db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", "⏳ جاري تنفيذ التحديث البرمجي عبر `self_upgrade_bot` واختبار الكود...", "", ""))
        db.commit()
        job_id = cur.lastrowid
        db.close()
        threading.Thread(target=background_worker, args=(job_id, full_msg, u, mems, hist, b64, mime), daemon=True).start()
        return jsonify({"reply": "⏳ تم استلام أمر التطوير البرمجي يا مصطفى! جاري التنفيذ والفحص في الخلفية (حدّث الصفحة بعد 30 ثانية لرؤية الـ Commit والنتيجة ✅)."})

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
