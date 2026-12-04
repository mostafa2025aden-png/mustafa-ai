import os, re, base64, random, string, requests
from flask import Flask, request, jsonify, render_template_string, session
from db import get_db
from tools import read_pdf, read_url, web_search, make_tts, make_image, make_video

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "mustafa_cloud_secret_2026")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
OWNER_PASS = os.environ.get("OWNER_PASSWORD", "Mustafa2026@")

def ask_gemini(prompt, is_owner, mems, hist, img_b64=None, mime="image/jpeg"):
    d = "generative" + "language." + "googleapis.com"
    url = f"https://{d}/v1beta/models/gemini-3.5-flash-lite:generateContent"
    role = "أنت Mustafa AI، المساعد الذكي والمطور الخاص لمصطفى (المالك). لديك أدوات حقيقية للصوت والصور والفيديو والبحث وقراءة PDF والروابط. أجب بالعربية باحترافية." if is_owner else "أنت Mustafa AI، مساعد ذكاء اصطناعي متكامل. أجب بالعربية باحترافية."
    parts = [{"text": prompt}]
    if img_b64: parts.append({"inline_data": {"mime_type": mime, "data": img_b64}})
    payload = {"systemInstruction": {"parts": [{"text": f"{role}\nالذاكرة:\n{mems}\nالسياق:\n{hist}"}]}, "contents": [{"parts": parts}]}
    res = {}
    for _ in range(3):
        try:
            res = requests.post(url, headers={"x-goog-api-key": GEMINI_KEY}, json=payload, timeout=50).json(); break
        except Exception as e:
            res = {"error": {"message": str(e)}}
    try: return res["candidates"][0]["content"]["parts"][0]["text"]
    except Exception: return f"تنبيه: {res.get('error', {}).get('message', 'خطأ في الاتصال')}"

HTML_UI = """<!DOCTYPE html><html lang=ar dir=rtl><head><meta charset=UTF-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mustafa AI Pro</title><link rel=manifest href=/manifest.json><script>if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')</script><style>
body{background:#0b0f19;color:#e2e8f0;font-family:sans-serif;margin:0;display:flex;flex-direction:column;height:100dvh}
header{background:#111827;padding:10px 12px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1f2937;gap:6px;flex-wrap:wrap}
.badge{background:#2563eb;padding:4px 9px;border-radius:10px;font-size:12px}.owner{background:#059669}
#bar{background:#161e2e;padding:6px 12px;display:flex;gap:6px;overflow-x:auto;border-bottom:1px solid #1f2937;align-items:center}
.rm{background:#1f2937;color:#cbd5e1;padding:4px 10px;border-radius:8px;font-size:12px;text-decoration:none;white-space:nowrap}.act{background:#2563eb;color:#fff}
#chat{flex:1;overflow-y:auto;padding:14px 14px 105px 14px;display:flex;flex-direction:column;gap:10px}
.msg{max-width:86%;padding:11px;border-radius:14px;line-height:1.6;white-space:pre-wrap;word-wrap:break-word}
.user{background:#2563eb;align-self:flex-start}.ai{background:#1e293b;align-self:flex-end;border:1px solid #334155}
pre{background:#090d16;padding:10px;border-radius:8px;overflow-x:auto;direction:ltr;text-align:left;border:1px solid #334155}
img,video{max-width:100%;border-radius:10px;margin-top:8px}
footer{position:fixed;bottom:0;left:0;right:0;background:#111827;padding:8px;display:flex;gap:5px;align-items:center;border-top:1px solid #1f2937}
input[type=text]{flex:1;background:#1f2937;border:none;color:#fff;padding:10px;border-radius:10px;outline:none;min-width:80px}
button,label{background:#2563eb;color:#fff;border:none;padding:9px 10px;border-radius:10px;font-weight:bold;cursor:pointer;font-size:13px}
</style></head><body>
<header>
  <div><b>🧠 Mustafa AI</b> <a href=/gallery style="color:#38bdf8;font-size:12px;margin-right:5px;text-decoration:none">📂 المعرض</a>{% if is_owner %} <a href=/admin style="color:#34d399;font-size:12px;margin-right:5px;text-decoration:none">⚙️ الإدارة</a>{% endif %}</div>
  <div style="display:flex;gap:5px;align-items:center">
    <span class="badge {{ 'owner' if is_owner else '' }}">{{ 'المالك 👑' if is_owner else 'رصيد: ' ~ pts }}</span>
    {% if not is_owner %}<button onclick=redeem() style="padding:4px 7px;font-size:11px;background:#d97706">شحن</button><button onclick=auth() style="padding:4px 7px;font-size:11px">دخول</button>{% endif %}
  </div>
</header>
<div id=bar>
  <button onclick=newRoom() style="padding:4px 8px;font-size:12px;background:#059669">+ غرفة</button>
  {% for r in rooms %}<a href="/?room={{r[0]}}" class="rm {{ 'act' if r[0]==cur_room else '' }}">{{r[1]}}</a>{% endfor %}
  <button onclick=delRoom() style="padding:4px 8px;font-size:12px;background:#dc2626;margin-right:auto">🗑️</button>
</div>
<div id=chat>
  <div class=msg ai>أهلاً بك يا {{user}}! ارفع صورة 📷 أو ملف PDF 📄، تكلم بالصوت 🎤، الصق رابطاً، أو اطلب تصميم صورة وفيديو.</div>
  {% for m in hist %}<div class="msg {{m[0]}}">{{m[1]}}{% if m[2]=='image' %}<br><img src="{{m[3]}}">{% elif m[2]=='video' %}<br><video controls src="{{m[3]}}"></video>{% endif %}</div>{% endfor %}
</div>
<footer>
  <label title="صورة">📷<input type=file id=img accept=image/* hidden onchange="hint('✅ تم اختيار الصورة')"></label>
  <label title="ملف PDF" style="background:#7c3aed">📄<input type=file id=pdf accept=".pdf,.txt" hidden onchange="hint('✅ تم اختيار الملف')"></label>
  <button onclick=mic() style="background:#059669">🎤</button>
  <input type=text id=inp placeholder="اكتب، اسأل، أو الصق رابطاً..." onkeypress="if(event.key==='Enter')send()">
  <button onclick=send()>إرسال</button>
</footer>
<script>
const ROOM={{cur_room}};document.getElementById('chat').scrollTop=999999;
function hint(t){document.getElementById('inp').placeholder=t}
async function auth(){let u=prompt('اسم المستخدم (أو اتركه فارغاً لدخول المالك):'),p=prompt('كلمة المرور:');if(!p)return;let r=await fetch('/auth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({u:u||'mustafa',p:p})});let d=await r.json();if(d.ok)location.reload();else alert(d.msg||'خطأ')}
async function redeem(){let c=prompt('أدخل كود شحن النقاط:');if(!c)return;let r=await fetch('/redeem',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:c})});let d=await r.json();alert(d.msg);if(d.ok)location.reload()}
async function newRoom(){let t=prompt('اسم المحادثة الجديدة:');if(!t)return;let r=await fetch('/room',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t})});let d=await r.json();location.href='/?room='+d.id}
async function delRoom(){if(!confirm('حذف هذه الغرفة؟'))return;await fetch('/room?id='+ROOM,{method:'DELETE'});location.href='/'}
function mic(){let S=window.SpeechRecognition||window.webkitSpeechRecognition;if(!S)return alert('غير مدعوم');let rec=new S();rec.lang='ar-SA';rec.onresult=e=>{document.getElementById('inp').value=e.results[0][0].transcript;window.autoSpk=true;send()};rec.start()}
async function speak(t){let r=await fetch('/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})});let d=await r.json();new Audio(d.url).play()}
function fmt(t){return t.replace(/```([\s\(\S\)]*?)```/g,(m,c)=>`<pre><button onclick="navigator.clipboard.writeText(this.parentElement.innerText.replace('نسخ\\n',''))" style="float:right;padding:2px 6px;font-size:11px">نسخ</button>\n${c}</pre>`)}
async function send(){let inp=document.getElementById('inp'),txt=inp.value.trim(),im=document.getElementById('img').files[0],pd=document.getElementById('pdf').files[0];if(!txt&&!im&&!pd)return;inp.value='';inp.placeholder='اكتب، اسأل، أو الصق رابطاً...';add(txt||(im?'[صورة]':'[ملف PDF]'),'user');let ld=add('⏳ جاري التنفيذ...','ai');let fd=new FormData();fd.append('msg',txt||'حلل المحتوى المرفق بالتفصيل');fd.append('room',ROOM);if(im){fd.append('image',im);document.getElementById('img').value=''}if(pd){fd.append('pdf',pd);document.getElementById('pdf').value=''}let r=await fetch('/chat',{method:'POST',body:fd});let d=await r.json();ld.innerHTML=fmt(d.reply)+' <button onclick="speak(this.parentElement.innerText)" style="padding:2px 6px;font-size:11px">🔊</button>';if(window.autoSpk){window.autoSpk=false;speak(d.reply)}if(d.image)ld.innerHTML+='<br><img src="'+d.image+'">';if(d.video)ld.innerHTML+='<br><video controls src="'+d.video+'"></video>';document.getElementById('chat').scrollTop=999999}
function add(t,c){let d=document.createElement('div');d.className='msg '+c;d.textContent=t;document.getElementById('chat').appendChild(d);document.getElementById('chat').scrollTop=999999;return d}
</script></body></html>"""

@app.route("/manifest.json")
def manifest():
    return jsonify({"name":"Mustafa AI Pro","short_name":"Mustafa AI","start_url":"/","display":"standalone","background_color":"#0b0f19","theme_color":"#0b0f19","icons":[{"src":"/static/icon.png","sizes":"512x512","type":"image/png"}]})

@app.route("/sw.js")
def sw():
    return "self.addEventListener('fetch',e=>{});", 200, {"Content-Type":"application/javascript"}

@app.route("/tts", methods=["POST"])
def tts():
    return jsonify({"url": make_tts(request.json.get("text", ""))})

@app.route("/gallery")
def gallery():
    os.makedirs("static/outputs", exist_ok=True)
    fs = sorted(os.listdir("static/outputs"), reverse=True)
    it = "".join([f"<video controls src=/static/outputs/{f} style=width:100%;margin-top:10px></video>" if f.endswith(".mp4") else f"<img src=/static/outputs/{f} style=width:100%;margin-top:10px>" for f in fs if not f.startswith("tmp_") and f.endswith((".mp4",".jpg"))])
    return f"<html dir=rtl style=background:#0b0f19;color:#fff;font-family:sans-serif;padding:15px><a href=/ style=color:#38bdf8>⬅️ رجوع</a><h3>📂 المعرض</h3>{it}</html>"

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("is_owner"): return "غير مصرح", 403
    db = get_db()
    if request.method == "POST":
        pts = int(request.form.get("pts", 50))
        code = "M-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        db.execute("INSERT INTO codes(code, points) VALUES(?,?)", (code, pts)); db.commit()
    codes = db.execute("SELECT code, points, used FROM codes ORDER BY rowid DESC LIMIT 20").fetchall()
    users = db.execute("SELECT username, points FROM users").fetchall()
    db.close()
    c_html = "".join([f"<li><b>{c[0]}</b> ({c[1]} نقطة) - {'مستخدم' if c[2] else 'جاهز'}</li>" for c in codes])
    u_html = "".join([f"<li>{u[0]} : {u[1]} نقطة</li>" for u in users])
    return f"<html dir=rtl style=background:#0b0f19;color:#fff;font-family:sans-serif;padding:15px><a href=/ style=color:#38bdf8>⬅️ رجوع</a><h2>⚙️ لوحة تحكم المالك</h2><form method=post><input name=pts type=number value=50 style=padding:8px> <button style=padding:8px>توليد كود شحن</button></form><h3>الأكواد:</h3><ul>{c_html}</ul><h3>المستخدمون:</h3><ul>{u_html}</ul></html>"

@app.route("/auth", methods=["POST"])
def auth():
    d = request.json; u, p = d.get("u","").strip(), d.get("p","").strip()
    if p == OWNER_PASS:
        session["user"] = "مصطفى"; session["is_owner"] = True
        return jsonify({"ok": True})
    db = get_db()
    row = db.execute("SELECT password FROM users WHERE username=?", (u,)).fetchone()
    if row:
        if row[0] == p: session["user"] = u; session["is_owner"] = False; db.close(); return jsonify({"ok": True})
        db.close(); return jsonify({"ok": False, "msg": "كلمة المرور خاطئة"})
    db.execute("INSERT INTO users(username, password, points) VALUES(?,?,10)", (u, p)); db.commit(); db.close()
    session["user"] = u; session["is_owner"] = False
    return jsonify({"ok": True})

@app.route("/redeem", methods=["POST"])
def redeem():
    u = session.get("user", "زائر")
    if u == "زائر": return jsonify({"ok": False, "msg": "سجّل دخولك أولاً باسم مستخدم"})
    code = request.json.get("code", "").strip().upper()
    db = get_db()
    row = db.execute("SELECT points, used FROM codes WHERE code=?", (code,)).fetchone()
    if not row or row[1]: db.close(); return jsonify({"ok": False, "msg": "الكود غير صالح أو مستخدم"})
    db.execute("UPDATE codes SET used=1 WHERE code=?", (code,))
    db.execute("UPDATE users SET points=points+? WHERE username=?", (row[0], u))
    db.commit(); db.close()
    return jsonify({"ok": True, "msg": f"تم شحن {row[0]} نقطة بنجاح!"})

@app.route("/room", methods=["POST", "DELETE"])
def room():
    u = session.get("user", "زائر"); db = get_db()
    if request.method == "POST":
        cur = db.execute("INSERT INTO rooms(username, title) VALUES(?,?)", (u, request.json.get("title","محادثة")))
        rid = cur.lastrowid; db.commit(); db.close()
        return jsonify({"id": rid})
    db.execute("DELETE FROM rooms WHERE id=? AND username=?", (request.args.get("id"), u))
    db.execute("DELETE FROM msgs WHERE room_id=?", (request.args.get("id"),)); db.commit(); db.close()
    return jsonify({"ok": True})

@app.route("/")
def index():
    u = session.get("user", "زائر"); ow = session.get("is_owner", False); db = get_db()
    rooms = db.execute("SELECT id, title FROM rooms WHERE username=?", (u,)).fetchall()
    if not rooms:
        cur = db.execute("INSERT INTO rooms(username, title) VALUES(?,?)", (u, "الرئيسية")); db.commit()
        rooms = [(cur.lastrowid, "الرئيسية")]
    rid = int(request.args.get("room", rooms[0][0]))
    hist = db.execute("SELECT sender, text, mtype, murl FROM msgs WHERE room_id=? ORDER BY id ASC", (rid,)).fetchall()
    urow = db.execute("SELECT points FROM users WHERE username=?", (u,)).fetchone()
    pts = urow[0] if urow else 5
    db.close()
    return render_template_string(HTML_UI, user=u, is_owner=ow, pts=pts, rooms=rooms, cur_room=rid, hist=hist)

@app.route("/chat", methods=["POST"])
def chat():
    os.makedirs("static/outputs", exist_ok=True)
    msg = request.form.get("msg", "").strip(); rid = int(request.form.get("room", 1))
    im = request.files.get("image"); pd = request.files.get("pdf")
    u = session.get("user", "زائر"); ow = session.get("is_owner", False); db = get_db()
    if not ow:
        row = db.execute("SELECT points FROM users WHERE username=?", (u,)).fetchone()
        if not row:
            db.execute("INSERT INTO users(username, password, points) VALUES(?,?,5)", (u, "guest")); db.commit(); pts = 5
        else: pts = row[0]
        if pts <= 0: db.close(); return jsonify({"reply": "⚠️ انتهى رصيدك! اضغط على زر (شحن) بالأعلى."})
        db.execute("UPDATE users SET points=points-1 WHERE username=?", (u,)); db.commit()
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "user", msg, "", "")); db.commit()
    if msg.startswith(("تعلم:", "احفظ:")):
        fc = msg.split(":", 1)[1].strip()
        db.execute("INSERT INTO mems(username, fact) VALUES(?,?)", (u, fc)); db.commit(); db.close()
        return jsonify({"reply": f"✅ تم الحفظ في الذاكرة:\n{fc}"})
    mems = "\n".join([x[0] for x in db.execute("SELECT fact FROM mems WHERE username=?", (u,)).fetchall()])
    hist = "\n".join([f"{x[0]}:{x[1][:150]}" for x in db.execute("SELECT sender, text FROM msgs WHERE room_id=? ORDER BY id DESC LIMIT 8", (rid,)).fetchall()[::-1]])
    if pd:
        pdf_txt = read_pdf(pd)
        rp = ask_gemini(f"{msg}\n\nمحتوى الملف المرفق:\n{pdf_txt}", ow, mems, hist)
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "", "")); db.commit(); db.close()
        return jsonify({"reply": rp})
    if im:
        b64 = base64.b64encode(im.read()).decode()
        rp = ask_gemini(msg, ow, mems, hist, img_b64=b64, mime=im.mimetype)
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "", "")); db.commit(); db.close()
        return jsonify({"reply": rp})
    if ("صورة" in msg or "صوره" in msg) and any(w in msg for w in ["صمم", "اصنع", "ارسم"]):
        eng = ask_gemini(f"Short English image prompt only (max 8 words): {msg}", ow, "", "")
        iu = make_image(eng); rp = "🎨 تم تصميم الصورة:" if iu else "تعذر توليد الصورة."
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "image" if iu else "", iu or "")); db.commit(); db.close()
        return jsonify({"reply": rp, "image": iu})
    if "فيديو" in msg and any(w in msg for w in ["صمم", "اصنع", "اعمل", "سوي"]):
        sc = ask_gemini(f"اكتب نص تعليق صوتي عربي جذاب من 3 جمل قصيرة حول: {msg}", ow, mems, "")
        eng = ask_gemini(f"5 English visual keywords for: {msg}", ow, "", "")
        vu = make_video(sc, eng); rp = f"🎬 تم إنتاج الفيديو:\n{sc}"
        db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "video", vu)); db.commit(); db.close()
        return jsonify({"reply": rp, "video": vu})
    urls = re.findall(r"https?://[^\s]+", msg); ext = ""
    if urls: ext = f"\nمحتوى الرابط:\n{read_url(urls[0])}"
    elif any(w in msg for w in ["سعر", "اخبار", "أخبار", "اليوم", "ابحث", "كم", "متى", "2026"]): ext = f"\nنتائج البحث:\n{web_search(msg)}"
    rp = ask_gemini(msg + ext, ow, mems, hist)
    db.execute("INSERT INTO msgs(room_id, sender, text, mtype, murl) VALUES(?,?,?,?,?)", (rid, "ai", rp, "", "")); db.commit(); db.close()
    return jsonify({"reply": rp})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
