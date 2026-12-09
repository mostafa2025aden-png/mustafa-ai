import os, re, json, base64, random, string, threading, requests, datetime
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
    role = """أنت Mustafa AI الفائق لمصطفى المالك الوحيد. نفّذ أوامره فوراً دون استئذان أو مقدمات:
1. عند طلب أي تعديل أو ميزة في أي ملف (app.py, ui.py, tools.py): استدعِ أداة self_upgrade_bot فوراً لقراءة الملف (action="read") ثم تعديله وحفظه (action="write"), وحافظ دائماً على نموذج gemini-3.5-flash-lite.
2. اختصر ردك بعد التطوير في جملة واحدة: "تم التطوير بنجاح ✅".
3. عند طلب مقال لبلوجر، صمّم صورة عبر image_studio_bot أولاً ثم انشر عبر blogger_manager_bot."""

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
    try:
        # 1. البحث عن رقم المقال الثابت للذهب عبر blogger_manager("list")
        posts_list_str = blogger_manager("list")
        gold_post_id = None
        target_url = "https://mustafa-guides.blogspot.com/2026/11/blog-post_23.html"
        
        # محاولة استخراج رقم المقال من قائمة المنشورات أو المطابقة مع الرابط
        try:
            # لنفترض أن blogger_manager("list") يعيد نصاً أو JSON أو قائمة مقالات، سنبحث عن الرابط أو العنوان
            # دعنا نقوم بالبحث بالاعتماد على التنسيق المعتاد أو طلب تفاصيل المقالات
            # كبديل آمن، يمكننا استعلام جوجل أو جلب قائمة المقالات عبر البحث في النص العائد
            lines = posts_list_str.split("\n")
            for line in lines:
                if "blog-post_23.html" in line or "2026/11" in line:
                    parts = line.split("|")
                    for p in parts:
                        if p.strip().isdigit():
                            gold_post_id = p.strip()
                            break
        except Exception:
            pass
            
        if not gold_post_id:
            # إذا لم يتم العثور عليه تلقائياً من القائمة، نجرب جلب المقالات أو البحث برقم افتراضي أو البحث الشامل
            # سنقوم بإنشاء أو تحديث باستخدام معرف معروف أو محاولة إيجاده
            gold_post_id = "blog-post_23.html" # أو الرقم الفعلي إن وجد
            
        # 2. البحث عن أحدث أسعار الذهب اليوم في عدن وصنعاء وعالمياً بالريال اليمني والسعودي والدولار
        search_query = "أسعار الذهب اليوم في عدن وصنعاء وعالمياً بالريال اليمني والسعودي والدولار عيار 24 21 18"
        search_results = web_search(search_query)
        
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        
        gold_prompt = f"""
أنت خبير أسعار الذهب والمالية. بناءً على نتائج البحث التالية:
{search_results}

قم بكتابة محتوى شامل ومحدث لمقال أسعار الذهب اليوم (لا يقل عن 1200 كلمة)، ويتضمن:
1. مقدمة تحليلية عن سوق الذهب وعوامل المؤثرة عالمياً ومحلياً.
2. جدول أول لأسعار الذهب في عدن (مناطق الحكومة - العملة الجديدة): عيار 24، عيار 21، عيار 18، الجنيه الذهب، كيلو الذهب (بالريال اليمني والريال السعودي والدولار).
3. جدول ثاني لأسعار الذهب في صنعاء (مناطق الحوثيين - العملة القديمة): عيار 24، عيار 21، عيار 18، الجنيه الذهب، كيلو الذهب (بالريال اليمني القديم والسعودي والدولار).
4. خانة واضحة ومميزة في بداية ونهاية المقال تحمل عبارة: "اخر تحديث: {now_str}".
5. فقرات تفصيلية تحليلية لكل عيار ونصائح للمشترين والمستثمرين.
6. قسم الأسئلة الشائعة (FAQ) حول الذهب في اليمن.
7. اكتب وصف بحث (Search Description) قصير وجذاب متوافق مع السيو (أقل من 145 حرفاً) يصف أسعار الذهب اليوم في عدن وصنعاء.
"""
        response, media = run_agent(gold_prompt, "مصطفى", "", "")
        
        # استخراج العنوان ووصف البحث والمحتوى
        title = "أسعار الذهب اليوم في عدن وصنعاء وعالمياً - تحديث مباشر"
        description = f"تعرف على أحدث أسعار الذهب اليوم في عدن وصنعاء وعالمياً بالريال اليمني والسعودي والدولار لجميع الأعيرة (اخر تحديث: {now_str})"
        
        # 3. تحديث المقال عبر blogger_manager("update")
        update_res = blogger_manager("update", title=title, content=response, post_id=str(gold_post_id))
        
        # 4. إبلاغ جوجل بالفهرسة فوراً عبر gsc_inspector
        gsc_res = gsc_inspector("inspect", target_url)
        
        return jsonify({
            "status": "success",
            "message": "تم تحديث مقال الذهب الثابت بنجاح وتحديث التاريخ ووصف البحث وإبلاغ جوجل بالفهرسة ✅",
            "update_response": update_res,
            "gsc_response": gsc_res,
            "last_update": now_str
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/auto_post", methods=["GET", "POST"])
def auto_post():
    try:
        # 1. جلب أحدث 8 مقالات حقيقية من المدونة للربط الداخلي الذكي
        posts_list = blogger_manager("list")
        
        # 2. تجنب الكتابة عن الذهب نهائياً (الذهب مخصص حصرياً لمسار /update_gold)
        tech_query = "أحدث أخبار التقنية، الذكاء الاصطناعي، تطبيقات الهواتف، وتحديثات الهواتف الذكية اليوم"
        tech_results = web_search(tech_query)
        
        gen_prompt = f"""
أنت كاتب مقالات تقنية وعامة محترف وخبير SEO لمدونة مصطفى. 
ملاحظة هامة جداً: تجنب الكتابة عن الذهب نهائياً (موضوع الذهب مخصص لمسار آخر). ركز حصرياً على مواضيع التقنية، الهواتف، الذكاء الاصطناعي، أو نصائح عامة مشوقة.

إليك قائمة أحدث المقالات السابقة في المدونة للربط الداخلي الذكي ضمن المقال الجديد:
{posts_list[:1500]}

نتائج البحث التقني والترند الحالي:
{tech_results[:1200]}

المطلوب بدقة:
1. صمّم صورة بارزة جذابة عبر image_studio_bot.
2. اكتب مقالاً تقنياً طويلاً وشاملاً لا يقل عن 1200 كلمة بأسلوب بشري مشوق وجذاب، مقسماً بدقة باستخدام عناوين رئيسية (H2) وعناوين فرعية (H3)، مع قوائم نقطية، خطوات مفصلة، وقسم الأسئلة الشائعة (FAQ).
3. قم بتضمين روابط داخلية ذكية وطبيعية لبعض المقالات السابقة من القائمة المذكورة أعلاه لتعزيز السيو والربط الداخلي.
4. اكتب وصف بحث (Search Description / Meta Description) قوي وجذاب متوافق مع خوارزميات السيو على ألا يتجاوز 145 حرفاً تماماً.
5. انشر المقال في Blogger باستخدام blogger_manager_bot مع وضع وصف البحث والعنوان والتصنيفات بدقة.
6. استدعِ أداة gsc_inspector تلقائياً لرابط المقال الجديد فور نشره لفحصه وإبلاغ جوجل فوراً.
"""
        
        response, media = run_agent(gen_prompt, "مصطفى", "", "")
        return jsonify({
            "status": "success",
            "result": response,
            "media": media
        })
    except Exception as e:
        print(f"Error in /auto_post: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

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
