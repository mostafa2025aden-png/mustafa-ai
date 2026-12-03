import os,re,base64,requests
from flask import Flask,request,jsonify,render_template_string,session
from config import GEMINI_API_KEY,OWNER_PASSWORD,FREE_USER_LIMIT,MODEL_NAME
from memory_engine import save_memory,get_memories,check_and_increment_usage,save_msg,get_msgs
from tools_engine import generate_image,generate_video,web_search,read_url
app=Flask(__name__)
app.secret_key="m2026"
def ask_ai(p,ow,m,h,img=None,mt="image/jpeg"):
 d="generative"+"language."+ "googleapis.com"
 u=f"https://{d}/v1beta/models/{MODEL_NAME}:generateContent"
 r="You are Mustafa AI, personal partner of owner Mustafa. You HAVE real built-in tools for Voice Audio, Image Generation, Video Creation, Web Search, and Vision. Never say you are text-only. Reply in Arabic." if ow else "You are Mustafa AI. Reply in Arabic."
 pts=[{"text":p}]
 if img:pts.append({"inline_data":{"mime_type":mt,"data":img}})
 pl={"systemInstruction":{"parts":[{"text":f"{r}\nMemory:\n{m}\nHistory:\n{h}"}]},"contents":[{"parts":pts}]}
 res={}
 for _ in range(3):
  try:
   res=requests.post(u,headers={"x-goog-api-key":GEMINI_API_KEY.strip()},json=pl,timeout=45).json();break
  except Exception as e:res={"error":{"message":str(e)}}
 try:return res["candidates"][0]["content"]["parts"][0]["text"]
 except Exception:return str(res)
HTML="""<!DOCTYPE html><html lang=ar dir=rtl><head><meta charset=UTF-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Mustafa AI</title><link rel=manifest href=/manifest.json><script>if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')</script><style>body{background:#0b0f19;color:#e2e8f0;font-family:sans-serif;margin:0;display:flex;flex-direction:column;height:100dvh}header{background:#111827;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1f2937}.badge{background:#2563eb;padding:4px 10px;border-radius:12px;font-size:12px}.owner{background:#059669}#chat{flex:1;overflow-y:auto;padding:14px 14px 95px 14px;display:flex;flex-direction:column;gap:10px}.msg{max-width:85%;padding:11px;border-radius:14px;line-height:1.6;white-space:pre-wrap;word-wrap:break-word}.user{background:#2563eb;align-self:flex-start}.ai{background:#1e293b;align-self:flex-end;border:1px solid #334155}img,video{max-width:100%;border-radius:10px;margin-top:8px}footer{position:fixed;bottom:0;left:0;right:0;background:#111827;padding:8px;display:flex;gap:6px;align-items:center;border-top:1px solid #1f2937}input[type=text]{flex:1;background:#1f2937;border:none;color:#fff;padding:11px;border-radius:10px;outline:none}button,label{background:#2563eb;color:#fff;border:none;padding:10px 12px;border-radius:10px;font-weight:bold;cursor:pointer}</style></head><body><header><div><b>Mustafa AI</b> <a href=/gallery style="color:#38bdf8;font-size:13px;margin-right:6px;text-decoration:none">المعرض</a></div><div><span class="badge {{ 'owner' if is_owner else '' }}">{{ 'المالك 👑' if is_owner else 'زائر' }}</span>{% if not is_owner %}<button onclick=login() style="padding:4px 8px;font-size:12px">دخول المالك</button>{% endif %}</div></header><div id=chat><div class=msg ai>أهلاً بك في Mustafa AI! أبحث في الإنترنت، أقرأ الروابط، أحلل الصور 📷، أسمعك 🎤، أصمم صوراً وفيديوهات، وأحفظ كل محادثاتك.</div>{% for m in hist %}<div class="msg {{m[0]}}">{{m[1]}}{% if m[2]=='image' %}<br><img src="{{m[3]}}">{% elif m[2]=='video' %}<br><video controls src="{{m[3]}}"></video>{% endif %}</div>{% endfor %}</div><footer><label>📷<input type=file id=img accept=image/* hidden onchange="document.getElementById('inp').placeholder='✅ الصورة جاهزة! اكتب سؤالك أو اضغط إرسال'"></label><button onclick=mic() style=background:#059669>🎤</button><input type=text id=inp placeholder="اكتب طلبك أو الصق رابطاً..."><button onclick=send()>إرسال</button></footer><script>
document.getElementById("chat").scrollTop = 999999;
async function login(){
  let p = prompt("أدخل كلمة مرور المالك:");
  if(!p) return;
  let r = await fetch("/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password:p})});
  if((await r.json()).ok) location.reload(); else alert("كلمة المرور خاطئة");
}
function mic(){
  let S = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!S) return alert("الصوت غير مدعوم");
  let rec = new S(); rec.lang = "ar-SA";
  rec.onresult = e => { document.getElementById("inp").value = e.results[0][0].transcript; window.autoSpeak = true; send(); };
  rec.start();
}
async function speak(t){ let r = await fetch("/tts",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text:t})}); let d = await r.json(); new Audio(d.url).play(); }
async function send(){
  let inp = document.getElementById("inp"), txt = inp.value.trim(), f = document.getElementById("img").files[0];
  if(!txt && !f) return;
  inp.value = "";
  add(txt || "[صورة مرفقة]", "user");
  let ld = add("⏳ جاري التفكير والتنفيذ...", "ai");
  let fd = new FormData();
  fd.append("msg", txt || "حلل هذه الصورة بالتفصيل");
  if(f){ fd.append("image", f); document.getElementById("img").value = ""; }
  let r = await fetch("/chat", {method:"POST", body:fd});
  let d = await r.json();
  ld.textContent = d.reply + " ";
  let b = document.createElement("button"); b.textContent = "🔊"; b.style.cssText = "padding:2px 6px;font-size:12px";
  b.onclick = () => speak(d.reply); ld.appendChild(b); if(window.autoSpeak){ window.autoSpeak = false; speak(d.reply); }
  if(d.image){ let im = document.createElement("img"); im.src = d.image; ld.appendChild(im); }
  if(d.video){ let vd = document.createElement("video"); vd.controls = true; vd.src = d.video; ld.appendChild(vd); }
  document.getElementById("chat").scrollTop = 999999;
}
function add(t, c){
  let d = document.createElement("div"); d.className = "msg " + c; d.textContent = t;
  document.getElementById("chat").appendChild(d);
  document.getElementById("chat").scrollTop = 999999;
  return d;
}
</script></body></html>"""

@app.route("/tts",methods=["POST"])
def tts():
    import subprocess, time, re
    txt = re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", request.json.get("text",""))[:400]
    fn = f"tts_{int(time.time())}.mp3"
    fp = os.path.join("static", "outputs", fn)
    subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", txt, "--write-media", fp], check=True)
    return jsonify({"url": f"/static/outputs/{fn}"})

@app.route("/gallery")
def gallery():
    fs=sorted(os.listdir("static/outputs"),reverse=True)
    it="".join([f"<video controls src=/static/outputs/{f} style=width:100%;margin-top:10px></video>" if f.endswith(".mp4") else f"<img src=/static/outputs/{f} style=width:100%;margin-top:10px>" for f in fs if not f.startswith("v_") and f.endswith((".mp4",".jpg"))])
    return f"<html dir=rtl style=background:#0b0f19;color:#fff;font-family:sans-serif;padding:15px><a href=/ style=color:#38bdf8>Back</a><h3>المعرض</h3>{it}</html>"


@app.route("/manifest.json")
def manifest():
    return jsonify({"name":"Mustafa AI Pro","short_name":"Mustafa AI","start_url":"/","display":"standalone","background_color":"#0b0f19","theme_color":"#0b0f19","icons":[{"src":"static/icon.png","sizes":"512x512","type":"image/png"}]})

@app.route("/sw.js")
def sw():
    return "self.addEventListener('fetch',e=>{});", 200, {"Content-Type":"application/javascript"}

@app.route("/")
def index():
    ow=session.get("is_owner",False);rt="owner" if ow else "guest"
    return render_template_string(HTML,is_owner=ow,hist=get_msgs(rt))

@app.route("/login",methods=["POST"])
def login():
    if request.json.get("password")==OWNER_PASSWORD:session["is_owner"]=True;return jsonify({"ok":True})
    return jsonify({"ok":False})

@app.route("/chat",methods=["POST"])
def chat():
    msg=request.form.get("msg","").strip();img_f=request.files.get("image");ow=session.get("is_owner",False);rt="owner" if ow else "guest"
    if not ow and not check_and_increment_usage(request.remote_addr,FREE_USER_LIMIT):return jsonify({"reply":"Daily limit reached."})
    save_msg(rt,"user",msg)
    if msg.startswith(("تعلم:","احفظ:")):
        fc=msg.split(":",1)[1].strip();save_memory(rt,fc);rp=f"Saved:\n{fc}";save_msg(rt,"ai",rp);return jsonify({"reply":rp})
    mems=get_memories(rt);hist="\n".join([f"{x[0]}:{x[1][:150]}" for x in get_msgs(rt)[-8:]])
    if img_f:
        b64=base64.b64encode(img_f.read()).decode();rp=ask_ai(msg,ow,mems,hist,b64,img_f.mimetype);save_msg(rt,"ai",rp);return jsonify({"reply":rp})
    if ("صورة" in msg or "صوره" in msg) and any(w in msg for w in ["صمم","اصنع","ارسم"]):
        eng=ask_ai(f"Short English image prompt only (max 8 words): {msg}",ow,"","");iu,er=generate_image(eng);rp="Image:" if iu else f"Error:{er}";save_msg(rt,"ai",rp,"image" if iu else "",iu or "");return jsonify({"reply":rp,"image":iu})
    if "فيديو" in msg and any(w in msg for w in ["صمم","اصنع","اعمل","سوي"]):
        sc=ask_ai(f"Write a 3-sentence engaging Arabic voiceover script about: {msg}",ow,mems,"");eng=ask_ai(f"5 English keywords for: {msg}",ow,"","");vu,er=generate_video(sc,eng);rp=f"Video:\n{sc}" if vu else f"Error:{er}";save_msg(rt,"ai",rp,"video" if vu else "",vu or "");return jsonify({"reply":rp,"video":vu})
    urls=re.findall(r"https?://[^\s]+",msg);ext=""
    if urls:ext=f"\nURL Content:\n{read_url(urls[0])}"
    elif any(w in msg for w in ["سعر","اخبار","أخبار","اليوم","ابحث","كم","متى","2026"]):ext=f"\nSearch Results:\n{web_search(msg)}"
    rp=ask_ai(msg+ext,ow,mems,hist);save_msg(rt,"ai",rp);return jsonify({"reply":rp})

if __name__=="__main__":app.run(host="0.0.0.0",port=5000)
