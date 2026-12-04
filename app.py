import os, re, base64, random, string, requests
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from tools import read_pdf, read_url, web_search, run_python, make_tts, make_image, make_video

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mustafa_cloud_secret_2026")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OWNER_PASS = os.environ.get("OWNER_PASSWORD", "Mustafa2026@")

TOOLS_SPEC = [{"function_declarations": [
    {"name": "live_search_bot", "description": "Search the internet in real time for news, prices, facts, or any current topic.", "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]}},
    {"name": "url_reader_bot", "description": "Read and extract full text content from any webpage URL.", "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]}},
    {"name": "image_studio_bot", "description": "Generate high-resolution AI images and optionally overlay Arabic or English text cleanly on the image.", "parameters": {"type": "OBJECT", "properties": {"prompt": {"type": "STRING", "description": "Detailed English visual prompt"}, "overlay_text": {"type": "STRING", "description": "Text to write on the image if requested, else empty"}}, "required": ["prompt"]}},
    {"name": "video_studio_bot", "description": "Create a real narrated Arabic MP4 video with cinematic motion scenes.", "parameters": {"type": "OBJECT", "properties": {"script": {"type": "STRING", "description": "3 short engaging Arabic sentences for voiceover"}, "prompt": {"type": "STRING", "description": "English visual scene description"}}, "required": ["script", "prompt"]}},
    {"name": "python_sandbox_bot", "description": "Execute Python code for exact math, data analysis, or logic verification.", "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]}},
    {"name": "auto_memory_bot", "description": "Save important facts, rules, or preferences about the user permanently.", "parameters": {"type": "OBJECT", "properties": {"fact": {"type": "STRING"}}, "required": ["fact"]}}
]}]

def run_agent(prompt, is_owner, user, mems, hist, img_b64=None, mime="image/jpeg"):
    d = "generative" + "language." + "googleapis.com"
    url = f"https://{d}/v1beta/models/gemini-3.5-flash-lite:generateContent"
    role = (
        "أنت Mustafa AI، المساعد الذكي الفائق والمطور الخاص لمصطفى (المالك). "
        "لديك 6 روبوتات ذاتية مدمجة في عقلك (البحث الحي، قراءة الروابط، استوديو الصور والكتابة عليها، استوديو الفيديو الناطق، مفسر بايثون، والذاكرة الذاتية). "
        "استخدم الروبوت المناسب تلقائياً لأي طلب دون تردد. "
        "نسّق ردودك دائماً باحترافية عالية باستخدام عناوين Markdown واضحة، قوائم منقطة، جداول مقارنة منظمة، ومربعات أكواد. "
        "يُمنع منعاً باتاً توليد أو وصف أي محتوى إباحي أو خليع أو مخالف للأخلاق."
    )
    parts = [{"text": prompt}]
    if img_b64: parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    contents = [{"role": "user", "parts": parts}]
    media = {}
    for _ in range(4):
        payload = {"systemInstruction": {"parts": [{"text": f"{role}\nالمستخدم: {user}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]}, "contents": contents, "tools": TOOLS_SPEC}
        res = requests.post(url, headers={"x-goog-api-key": GEMINI_KEY}, json=payload, timeout=60).json()
        cand = res.get("candidates", [{}])[0].get("content", {})
        cparts = cand.get("parts", [])
        if not cparts:
            return f"تنبيه: {res.get('error', {}).get('message', 'تعذر الاتصال')}", media
        fcalls = [p["functionCall"] for p in cparts if "functionCall" in p]
        if not fcalls:
            txt = "".join([p.get("text", "") for p in cparts])
            return txt, media
        contents.append({"role": "model", "parts": cparts})
        fresp = []
        for fc in fcalls:
            fn, args = fc["name"], fc.get("args", {})
            if fn == "live_search_bot": out = web_search(args.get("query", ""))
            elif fn == "url_reader_bot": out = read_url(args.get("url", ""))
            elif fn == "image_studio_bot":
                iu = make_image(args.get("prompt", ""), args.get("overlay_text", ""))
                if iu: media["image"] = iu; out = "تم تصميم الصورة وحفظها بنجاح."
                else: out = "فشل توليد الصورة."
            elif fn == "video_studio_bot":
                vu = make_video(args.get("script", ""), args.get("prompt", ""))
                media["video"] = vu; out = "تم إنتاج الفيديو الناطق بنجاح."
            elif fn == "python_sandbox_bot": out = run_python(args.get("code", ""))
            elif fn == "auto_memory_bot":
                db = get_db(); db.execute("INSERT INTO mems(username, fact) VALUES(?,?)", (user, args.get("fact", ""))); db.commit(); db.close()
                out = "تم الحفظ في الذاكرة الدائمة."
            else: out = "أداة غير معروفة."
            fresp.append({"functionResponse": {"name": fn, "response": {"result": out}}})
        contents.append({"role": "user", "parts": fresp})
    return "تم تنفيذ المهام بنجاح.", media

HTML_UI = """<!DOCTYPE html><html lang=ar dir=rtl><head><meta charset=UTF-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mustafa AI Pro</title><link rel=manifest href=/manifest.json><script src="https://jsdelivr.net"></script><script>if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')</script><style>
*{box-sizing:border-box}body{background:#0b0f19;color:#e2e8f0;font-family:system-ui,-apple-system,sans-serif;margin:0;display:flex;flex-direction:column;height:100dvh}
header{background:#111827;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1f2937}
.badge{background:#2563eb;padding:4px 10px;border-radius:12px;font-size:12px;font-weight:bold}.owner{background:#059669}
#sb{position:fixed;top:0;right:-290px;width:280px;height:100%;background:#111827;border-left:1px solid #1f2937;z-index:50;transition:.25s;padding:15px;overflow-y:auto;display:flex;flex-direction:column;gap:12px}
#sb.open{right:0}#ov{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:40}#ov.open{display:block}
.card{background:#1e293b;padding:10px;border-radius:12px;border:1px solid #334155}
.sb-in{width:100%;background:#0f172a;border:1px solid #334155;color:#fff;padding:8px;border-radius:8px;margin-top:6px;font-size:13px}
.rm{display:flex;justify-content:space-between;align-items:center;background:#1e293b;color:#cbd5e1;padding:7px 10px;border-radius:8px;font-size:13px;text-decoration:none;margin-top:5px}.act{background:#2563eb;color:#fff}
.bot-btn{width:100%;text-align:right;background:#1e293b;border:1px solid #334155;color:#e2e8f0;padding:8px;border-radius:8px;margin-top:5px;cursor:pointer;font-size:12px}
#chat{flex:1;overflow-y:auto;padding:14px 14px 105px 14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:90%;padding:12px 14px;border-radius:16px;line-height:1.7;word-wrap:break-word}
.user{background:#2563eb;align-self:flex-start;white-space:pre-wrap}.ai{background:#161e2e;align-self:flex-end;border:1px solid #2d3748;width:90%}
.ai h1,.ai h2,.ai h3{color:#38bdf8;margin:8px 0 4px 0}.ai table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}.ai th,.ai td{border:1px solid #334155;padding:6px 8px;text-align:right}.ai th{background:#1e293b}
.ai blockquote{border-right:3px solid #38bdf8;margin:6px 0;padding:4px 10px;background:#0f172a;border-radius:6px}
pre{background:#090d16;padding:10px;border-radius:10px;overflow-x:auto;direction:ltr;text-align:left;border:1px solid #334155;position:relative}
img,video{max-width:100%;border-radius:12px;margin-top:8px}
footer{position:fixed;bottom:0;left:0;right:0;background:#111827;padding:8px 10px;display:flex;gap:6px;align-items:center;border-top:1px solid #1f2937}
input[type=text]{flex:1;background:#1f2937;border:none;color:#fff;padding:10px 12px;border-radius:12px;outline:none;min-width:60px}
button,label{background:#2563eb;color:#fff;border:none;padding:9px 11px;border-radius:10px;font-weight:bold;cursor:pointer;font-size:13px}
</style></head><body>
<div id=ov onclick=tgl()></div>
<aside id=sb>
  <div style="display:flex;justify-content:space-between;align-items:center"><b>🧠 Mustafa AI Pro</b><button onclick=tgl() style="background:#334155;padding:4px 9px">✕</button></div>
  <div class=card>
    <div style="font-size:13px;font-weight:bold">👤 الحساب: {{user}}</div>
    {% if not is_owner %}
      <input id=em class=sb-in type=email placeholder="البريد الإلكتروني (أو اسمك)">
      <input id=pw class=sb-in type=password placeholder="كلمة المرور">
      <button onclick=login() style="width:100%;margin-top:7px">تسجيل الدخول / إنشاء حساب</button>
      <div style="display:flex;gap:5px;margin-top:7px"><input id=cd class=sb-in style="margin:0" placeholder="كود الشحن"><button onclick=redeem() style="background:#d97706">شحن</button></div>
    {% else %}
      <a href=/admin style="display:block;text-align:center;background:#059669;color:#fff;padding:7px;border-radius:8px;text-decoration:none;margin-top:7px;font-size:13px">⚙️ لوحة تحكم المالك</a>
    {% endif %}
    <a href=/gallery style="display:block;text-align:center;background:#1e40af;color:#fff;padding:7px;border-radius:8px;text-decoration:none;margin-top:6px;font-size:13px">📂 معرض الصور والفيديو</a>
  </div>
  <div class=card>
    <div style="font-size:12px;color:#94a3b8;font-weight:bold">🤖 الروبوتات السريعة</div>
    <button class=bot-btn onclick="useBot('اكتب لي مقالاً احترافياً متوافقاً مع SEO ومنسقاً بعناوين وجداول حول: ')">📝 روبوت مقالات المدونة</button>
    <button class=bot-btn onclick="useBot('ابحث لي في الإنترنت الآن عن أحدث المعلومات حول: ')">🌐 روبوت البحث الحي</button>
    <button class=bot-btn onclick="useBot('صمم لي صورة عالية الدقة واكتب فوقها بالعربي: ')">🎨 روبوت التصميم والكتابة</button>
