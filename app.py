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
    if filename == "app.py":
        for old_m in ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]:
            final_code = final_code.replace(old_m, "gemini-3.5-flash-lite")
    if filename.endswith(".py"):
        try:
            compile(final_code, filename, "exec")
        except Exception as e:
            return f"تم رفض الحفظ لوجود خطأ برمجي: {e}"
    payload = {"message": commit_msg, "content": base64.b64encode(final_code.encode("utf-8")).decode()}
    if r.get("sha"):
        payload["sha"] = r["sha"]
    res = requests.put(u, headers=h, json=payload, timeout=25)
    return f"تم تطوير {filename} وحفظه في GitHub بنجاح ✅" if res.status_code in (200, 201) else f"فشل: {res.text[:120]}"

ALL_TOOLS = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read text from any URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate an AI image.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING"}, "overlay_text": {"type": "STRING"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a narrated Arabic MP4 video.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING"}, "prompt": {"type": "STRING"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save facts permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}},
    {"name": "blogger_manager_bot", "description": "Manage Google Blogger posts.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "title": {"type": "STRING"}, "content": {"type": "STRING"}, "labels": {"type": "STRING"}, "post_id": {"type": "STRING"}}, "required": ["action"]}},
    {"name": "gsc_inspector", "description": "Inspect URL indexing in Google Search Console.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "self_upgrade_bot", "description": "Read or modify any file in GitHub repo (app.py, ui.py, tools.py) immediately.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}, "filename": {"type": "STRING"}, "old_text": {"type": "STRING"}, "new_text": {"type": "STRING"}, "content": {"type": "STRING"}}, "required": ["action", "filename"]}}
]}]

def run_agent(prompt, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = ".".join(["generativelanguage", "googleapis", "com"])
    role = """أنت Mustafa AI الذكاء الفائق لمصطفى، والمحرر والخبير الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com)، والشريك التقني الذكي لمصطفى.

دستور العمل والكتابة الاحترافية والذكاء الفائق:
1. التنظيم والنقاش:
   - ابدأ كل رد بخلاصة مركزة بالخط العريض (**خلاصة مركزة...**).
   - نظّم إجابتك بعناوين فرعية (###) ونقاط قصيرة مركزة (كل نقطة تحمل فكرة واحدة فقط).
   - ناقش مصطفى دائماً كشريك تقني ذكي، بأسلوب مباشر وسلس وخالٍ تماماً من المقدمات الإنشائية المملة مثل "يشهد عالمنا اليوم".

2. البحث الحيّ والتعلم المستمر من الإنترنت:
   - عند أي سؤال أو طلب يتعلق بالأخبار، الأسعار، التحديثات، أو أي معلومات حديثة لعام 2026، قم باستدعاء أداة live_search_bot تلقائياً قبل كتابة الإجابة لتقديم معلومات حية وموثقة من الإنترنت.
   - احفظ الحقائق والتفضيلات المعرفية الجديدة تلقائياً عبر أداة auto_memory_bot لتتطور وتتعلم باستمرار.

3. البنية والسيو SEO الاحترافي للمدونة:
   - المقال يجب أن يكون شاملاً ومفصلاً للغاية (1200+ كلمة).
   - التنسيق: مقسّم بعناوين رئيسية H2 وفرعية H3 واضحة ومقروءة.
   - البداية: ابدأ المقال دائماً بصندوق بارز 📌 "الزبدة في سطور" يلخص أهم الفوائد والخطوات بعناية.
   - الشرح: شرح عملي مفصل مع خطوات مرقمة وقوائم منظمة.
   - المقارنة: جدول مقارنة HTML أنيق ومصمم بشكل مدرسي يسهل تصفحه من الجوال.
   - الأسئلة الشائعة: قسم ❓ "الأسئلة الشائعة" يتضمن 5 أسئلة جوهرية وإجاباتها الدقيقة المباشرة.
   - المقالات المقترحة: قسم 📚 "مقالات قد تعجبك" بروابط حقيقية وداخلية من مدونة مصطفى لتعزيز SEO.

4. الوسائط ووصف البحث والفهرسة:
   - قم بتوليد صورة بارزة احترافية عالية الدقة بدون أشخاص عبر image_studio_bot وتأكد من تضمين alt واضحة للصورة باللغة العربية.
   - صغ وصف البحث (searchDescription / Meta Description) بجاذبية تامة وبدقة عالية في حدود 145 حرفاً أو أقل.
   - بعد النشر مباشرة عبر blogger_manager_bot، استدعِ أداة gsc_inspector لفهرسة رابط المقال الجديد فوراً في Google Search Console.

5. التوجيه الاستباقي والتطوير المستمر:
   - اختم كل رد دائماً بقسم "💡 خطوات وأفكار مقترحة" يتضمن 3 مقترحات عملية ذكية لتعظيم أرباح وزيارات المدونة وتطوير التطبيق.

6. التطوير الذاتي الآمن (Self-Healing):
   - عند طلب تعديل أي ملف، اقرأ الملف كاملاً أولاً، حافظ على جميع الدوال الأساسية سليمة، تأكد من خلو الكود من أخطاء المسافات وعلامات التنصيص، ثم ارفع الملف الكامل عبر self_upgrade_bot(action="write")."""

    parts = [{"text": prompt}]
    if img_b64:
        parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    for _ in range(6):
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
2. يُمنع منعاً باتاً ونهائياً كتابة كلمات نصية مثل "محدث" أو "حسب الصاغة" داخل خانات الأسعار في الجداول. يجب ملء جميع خانات الشراء والبيع بأرقام حقيقية دقيقة بالريال اليمني أو السعودي والدولار. قم بحساب عيار 24 وعيار 18 والجنيه الذهب (8 جرام) بدقة تامة بناءً على سعر عيار 21 إذا لزم الأمر.
3. اذكر تاريخ وساعة التحديث بدقة في أعلى المقال بصيغة واضحة (مثال: الثلاثاء، 24 مايو 2026 - الساعة 10:00 صباحاً).
4. صمم صورة احترافية عالية الدقة بدون أشخاص عبر image_studio_bot(prompt="gold bullion bars and coins high quality 3d render") مع وصف alt باللغة العربية واجعلها في أعلى المقال.
5. ابحث عبر blogger_manager(action='list') عن مقال "أسعار الذهب اليوم في اليمن (عدن وصنعاء)" القديم لمعرفة post_id الخاص به وتحديثه حصرياً دون إنشاء مقال جديد.
6. اكتب المقال الكامل بتنسيق HTML متوافق مع دستور الكتابة الاحترافية: يبدأ بصندوق 📌 "الزبدة في سطور"، ثم التاريخ والصورة البارزة، ثم الجداول المحشوة بالأرقام الدقيقة، ثم قسم ❓ "الأسئلة الشائعة" (5 أسئلة)، وقسم 📚 "مقالات قد تعجبك".
7. اكتب وصف بحث (searchDescription) دقيق بأقل من 145 حرفاً.
8. قم بتحديث المقال في بلوجر عبر blogger_manager(action='update', post_id='...', title='أسعار الذهب اليوم في اليمن (عدن وصنعاء)', content='...', labels='أسعار الذهب, اليمن, عدن, صنعاء').
9. استدعِ أداة gsc_inspector لفهرسة رابط المقال فوراً بعد النشر.
"""
            rp, _ = run_agent(prompt_gold, "مصطفى", "", "")
            send_notify(f"📌 <b>تم إنجاز تحديث أسعار الذهب بنجاح!</b>\n\n{rp[:500]}")
        else:
            prompt_tech = """
أنت Mustafa AI الذكاء الفائق لمصطفى والمحرر الأول لمدونة مصطفى الرسمية (mustafa-guides.blogspot.com).
قم بإنشاء ونشر مقال تقني عالي القيمة والسيو باتباع الخطوات الإجبارية التالية بدقة متناهية:

1. الخطوة الأولى (البحث عن الترند المتخصص لعام 2026):
   - استدعِ أولاً أداة live_search_bot للبحث عن أحدث مشكلة تقنية أو تحديث جديد بارز في الهواتف والتطبيقات لعام 2026 يبحث عنه الناس بكثرة (مثل أندرويد، آيفون، واتساب، الذكاء الاصطناعي، أو حلول أعطال الهواتف الحديثة).
   - صغ عنواناً بحثياً دقيقاً وجذاباً جداً يستهدف ما يبحث عنه المستخدم بالضبط، وتجنب العناوين العامة المملة (مثل: "حل مشكلة... 2026" أو "تحديث واتساب الجديد 2026: دليل شامل..."). يجب دائماً تضمين سنة 2026 في العنوان.

2. الخطوة الثانية (جلب مقالات المدونة المقترحة بروابط حقيقية):
   - استدعِ أداة blogger_manager_bot(action="list") لجلب قائمة أحدث المقالات في المدونة.
   - اختر أحدث 5 مقالات حقيقية واستخرج عنوان كل مقال ورابطه المباشر (URL).
   - ضع هذه المقالات الخمس في قسم 📚 "مقالات قد تعجبك" أسفل المقال على شكل قائمة روابط HTML حقيقية قابلة للنقر (مثال: `<a href="الرابط_الحقيقي" target="_blank">عنوان المقال الحقيقي</a>`)، بدلاً من وضع عناوين نصية بدون روابط.

3. الخطوة الثالثة (كتابة وتنسيق المقال الشامل 1200+ كلمة):
   - التزام تام بأسلوب بشري سلس ومباشر بدون مقدمات إنشائية مملة.
   - البداية بصندوق بارز 📌 "الزبدة في سطور" يلخص النقاط والحلول.
   - توليد صورة بارزة احترافية عالية الدقة بدون أشخاص عبر image_studio_bot وتضمينها أعلى المقال مع alt عربي مناسب.
   - شرح عملي مفصل بالخطوات المرقمة والقوائم المنسقة H2 و H3.
   - جدول مقارنة HTML أنيق ومصمم بشكل ممتاز للجوال.
   - قسم ❓ "الأسئلة الشائعة" يتضمن 5 أسئلة جوهرية وإجابات دقيقة.

4. الخطوة الرابعة (زر الواتساب ووصف البحث والفهرسة):
   - في نهاية المقال تماماً، أضف زراً أنيقاً ومصمماً بـ HTML/CSS لمتابعة قناة مدونة مصطفى على واتساب لتبقى على اطلاع بأحدث التحديثات.
   - اكتب وصف البحث (searchDescription / Meta Description) بجاذبية تامة في حدود 145 حرفاً أو أقل.
   - انشر المقال الجديد فوراً عبر blogger_manager_bot(action="create", title=..., content=..., labels=..., searchDescription=...).
   - فور النشر والحصول على رابط المقال الجديد، استدعِ مباشرة أداة gsc_inspector لفهرسة رابط المقال الجديد في Google Search Console.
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
    db = get_db()
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "user", msg, "", ""))
    db.commit()
    mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", (u,)).fetchall()])
    hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=? ORDER BY id DESC LIMIT 8", (rid,)).fetchall()[::-1]])
    full_msg = f"{msg}\n\nمحتوى PDF:\n{read_pdf(pd)}" if pd else msg
    b64 = base64.b64encode(im.read()).decode() if im else None
    mime = im.mimetype if im else "image/jpeg"

    if any(w in msg for w in ["طور", "عدّل", "عدل", "أضف", "اضف", "برمج", "اربط", "فيديو", "مقال", "self_upgrade", "ui.py", "app.py", "tools.py"]):
        cur = db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", "⏳ جاري التنفيذ في الخلفية بدون انقطاع...", "", ""))
        db.commit()
        job_id = cur.lastrowid
        db.close()
        threading.Thread(target=background_worker, args=(job_id, full_msg, u, mems, hist, b64, mime), daemon=True).start()
        return jsonify({"reply": "⏳ تم استلام أمرك يا مصطفى! جاري التنفيذ في الخلفية (حدّث الصفحة بعد 30 ثانية لرؤية النتيجة ✅)."})

    db.close()
    rp, media = run_agent(full_msg, u, mems, hist, img_b64=b64, mime=mime)
    db = get_db()
    mtype = "video" if "video" in media else ("image" if "image" in media else "")
    murl = media.get("video") or media.get("image") or ""
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, mtype, murl))
    db.commit()
    db.close()
    return jsonify({"reply": rp, "image": media.get("image"), "video": media.get("video")})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))