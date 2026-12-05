S_OPEN = "<" + "script>"
S_CLOSE = "<" + "/script>"
BR = "<" + "br>"

BODY = """<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mustafa AI Pro</title><link rel="manifest" href="/manifest.json">""" + S_OPEN.replace(">", ' src="https://cdn.jsdelivr.net/npm/marked/marked.min.js">') + S_CLOSE + """<style>
*{box-sizing:border-box}body{background:#0b0f19;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;display:flex;flex-direction:column;height:100dvh}
header{background:#111827;padding:10px 14px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1f2937}
.badge{background:#2563eb;padding:4px 10px;border-radius:12px;font-size:12px;font-weight:bold}.owner{background:#059669}
#sb{position:fixed;top:0;right:-290px;width:280px;height:100%;background:#111827;border-left:1px solid #1f2937;z-index:50;transition:.25s;padding:14px;overflow-y:auto;display:flex;flex-direction:column;gap:10px}
#sb.open{right:0}#ov{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:40}#ov.open{display:block}
.card{background:#1e293b;padding:10px;border-radius:12px;border:1px solid #334155}
.sb-in{width:100%;background:#0f172a;border:1px solid #334155;color:#fff;padding:8px;border-radius:8px;margin-top:6px;font-size:13px}
.rm{display:flex;justify-content:space-between;align-items:center;background:#1e293b;color:#cbd5e1;padding:7px 10px;border-radius:8px;font-size:13px;text-decoration:none;margin-top:5px}.act{background:#2563eb;color:#fff}
.bot-btn{width:100%;text-align:right;background:#1e293b;border:1px solid #334155;color:#e2e8f0;padding:8px;border-radius:8px;margin-top:5px;cursor:pointer;font-size:12px}
#chat{flex:1;overflow-y:auto;padding:14px 14px 135px 14px;display:flex;flex-direction:column;gap:12px}
.msg{max-width:90%;padding:12px 14px;border-radius:16px;line-height:1.7;word-wrap:break-word}
.user{background:#2563eb;align-self:flex-start;white-space:pre-wrap}.ai{background:#161e2e;align-self:flex-end;border:1px solid #2d3748;width:90%}
.ai h1,.ai h2,.ai h3{color:#38bdf8;margin:8px 0 4px 0}.ai table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}.ai th,.ai td{border:1px solid #334155;padding:6px;text-align:right}.ai th{background:#1e293b}
pre{background:#090d16;padding:10px;border-radius:10px;overflow-x:auto;direction:ltr;text-align:left;border:1px solid #334155;position:relative}
img,video{max-width:100%;border-radius:12px;margin-top:8px}
footer{position:fixed;bottom:0;left:0;right:0;background:#111827;padding:8px 10px;display:flex;flex-direction:column;gap:6px;border-top:1px solid #1f2937}
.footer-row-1{display:flex;gap:6px;justify-content:center;align-items:center}
.footer-row-2{display:flex;gap:6px;align-items:center;width:100%}
input[type=text]{flex:1;background:#1f2937;border:none;color:#fff;padding:10px 12px;border-radius:12px;outline:none;min-width:60px}
button,label{background:#2563eb;color:#fff;border:none;padding:9px 11px;border-radius:10px;font-weight:bold;cursor:pointer;font-size:13px}
.tool-btn{background:#1e293b;border:1px solid #334155;color:#e2e8f0;display:inline-flex;align-items:center;justify-content:center;gap:4px;padding:6px 12px;border-radius:8px;font-size:12px;cursor:pointer}
</style></head><body>"""
BODY += """<div id="ov" onclick="tgl()"></div>
<aside id="sb">
  <div style="display:flex;justify-content:space-between;align-items:center"><b>🧠 Mustafa AI Pro</b><button onclick="tgl()" style="background:#334155;padding:4px 9px">✕</button></div>
  <div class="card">
    <div style="font-size:13px;font-weight:bold">👤 الحساب: {{user}}</div>
    {% if not is_owner %}
      <input id="em" class="sb-in" type="email" placeholder="البريد الإلكتروني (أو اسمك)">
      <input id="pw" class="sb-in" type="password" placeholder="كلمة المرور">
      <button onclick="login()" style="width:100%;margin-top:7px">تسجيل الدخول / إنشاء حساب</button>
      <div style="display:flex;gap:5px;margin-top:7px"><input id="cd" class="sb-in" style="margin:0" placeholder="كود الشحن"><button onclick="redeem()" style="background:#d97706">شحن</button></div>
    {% else %}
      <a href="/admin" style="display:block;text-align:center;background:#059669;color:#fff;padding:7px;border-radius:8px;text-decoration:none;margin-top:7px;font-size:13px">⚙️ لوحة تحكم المالك</a>
    {% endif %}
    <a href="/gallery" style="display:block;text-align:center;background:#1e40af;color:#fff;padding:7px;border-radius:8px;text-decoration:none;margin-top:6px;font-size:13px">📂 معرض الصور والفيديو</a>
  </div>
  <div class="card">
    <div style="font-size:12px;color:#94a3b8;font-weight:bold">🤖 الروبوتات السريعة</div>
    <button class="bot-btn" onclick="useBot('اكتب لي مقالاً احترافياً متوافقاً مع SEO ومنسقاً بعناوين وجداول حول: ')">📝 روبوت مقالات المدونة</button>
    <button class="bot-btn" onclick="useBot('ابحث لي في الإنترنت الآن عن أحدث المعلومات حول: ')">🌐 روبوت البحث الحي</button>
    <button class="bot-btn" onclick="useBot('صمم لي صورة عالية الدقة واكتب فوقها بالعربي: ')">🎨 روبوت التصميم والكتابة</button>
    <button class="bot-btn" onclick="useBot('اصنع لي فيديو قصير ناطق بالعربي حول: ')">🎬 استوديو الفيديو الناطق</button>
  </div>
  <div class="card" style="flex:1">
    <button onclick="newRoom()" style="width:100%;background:#059669">+ محادثة جديدة</button>
    {% for r in rooms %}<div class="rm {{ 'act' if r[0]==cur_room else '' }}"><a href="/?room={{r[0]}}" style="color:inherit;text-decoration:none;flex:1">{{r[1]}}</a><span onclick="delRoom({{r[0]}})" style="cursor:pointer">🗑️</span></div>{% endfor %}
  </div>
</aside>
<header>
  <div style="display:flex;align-items:center;gap:8px"><button onclick="tgl()" style="background:#1f2937;padding:6px 10px">☰</button><b>Mustafa AI</b></div>
  <span class="badge {{ 'owner' if is_owner else '' }}">{{ 'المالك 👑' if is_owner else 'رصيد: ' ~ pts }}</span>
</header>
<div id="chat">
  <div class="msg ai">أهلاً بك يا **{{user}}**! أنا جاهز بجميع قدراتي: البحث الحي 🌐، قراءة الروابط وملفات PDF 📄، تحليل الصور 📷، التصميم والكتابة على الصور 🎨، وصناعة الفيديو الناطق 🎬.</div>
  {% for m in hist %}<div class="msg {{m[0]}}">{{m[1]}}{% if m[2]=='image' %}""" + BR + """<img src="{{m[3]}}">{% elif m[2]=='video' %}""" + BR + """<video controls src="{{m[3]}}"></video>{% endif %}</div>{% endfor %}
</div>
<footer>
  <div class="footer-row-1">
    <label class="tool-btn">📷 كاميرا<input type="file" id="img" accept="image/*" hidden onchange="hint('✅ تم اختيار الصورة')"></label>
    <label class="tool-btn" style="border-color:#7c3aed;color:#c084fc">📄 ملف<input type="file" id="pdf" accept=".pdf,.txt" hidden onchange="hint('✅ تم اختيار الملف')"></label>
    <button class="tool-btn" onclick="mic()" style="border-color:#059669;color:#34d399">🎤 مايك</button>
    <button class="tool-btn" onclick="useBot('ترجم النص التالي بدقة واحترافية مع مراعاة السياق: ')" style="border-color:#d97706;color:#fbbf24">🌐 ترجمة</button>
    <button class="tool-btn" onclick="useBot('اكتب لي مقالاً احترافياً متوافقاً مع SEO ومنسقاً بعناوين رئيسية وفرعية وجداول حول: ')" style="border-color:#2563eb;color:#60a5fa">📝 مقال SEO</button>
  </div>
  <div class="footer-row-2">
    <input type="text" id="inp" placeholder="اطلب أي شيء من Mustafa AI..." onkeypress="if(event.key==='Enter')send()">
    <button onclick="send()">إرسال</button>
  </div>
</footer>"""
JS = """
const ROOM={{cur_room}},chat=document.getElementById('chat');chat.scrollTop=999999;
function tgl(){document.getElementById('sb').classList.toggle('open');document.getElementById('ov').classList.toggle('open')}
function hint(t){document.getElementById('inp').placeholder=t}
function useBot(p){let i=document.getElementById('inp');i.value=p;i.focus()}
async function login(){let u=document.getElementById('em').value.trim(),p=document.getElementById('pw').value.trim();if(!p)return alert('أدخل كلمة المرور');let r=await fetch('/auth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({u:u||'mustafa',p:p})});let d=await r.json();if(d.ok)location.reload();else alert(d.msg||'خطأ')}
async function redeem(){let c=document.getElementById('cd').value.trim();if(!c)return;let r=await fetch('/redeem',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:c})});let d=await r.json();alert(d.msg);if(d.ok)location.reload()}
async function newRoom(){let t=prompt('عنوان المحادثة الجديدة:');if(!t)return;let r=await fetch('/room',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t})});let d=await r.json();location.href='/?room='+d.id}
async function delRoom(id){if(!confirm('حذف هذه المحادثة؟'))return;await fetch('/room?id='+id,{method:'DELETE'});location.href='/'}
function mic(){let S=window.SpeechRecognition||window.webkitSpeechRecognition;if(!S)return alert('غير مدعوم');let rec=new S();rec.lang='ar-SA';rec.onresult=e=>{document.getElementById('inp').value=e.results[0][0].transcript;window.autoSpk=true;send()};rec.start()}
async function speak(t){let r=await fetch('/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})});let d=await r.json();new Audio(d.url).play()}
function renderMD(el,txt){if(window.marked)el.innerHTML=marked.parse(txt);else el.textContent=txt;el.querySelectorAll('pre').forEach(p=>{let b=document.createElement('button');b.textContent='نسخ';b.style.cssText='position:absolute;top:6px;right:6px;padding:2px 7px;font-size:11px';b.onclick=()=>navigator.clipboard.writeText(p.innerText.replace(/^نسخ\\n?/,''));p.appendChild(b)})}
document.querySelectorAll('.msg.ai').forEach(el=>renderMD(el,el.textContent));
function add(t,c){let d=document.createElement('div');d.className='msg '+c;d.textContent=t;chat.appendChild(d);chat.scrollTop=999999;return d}
async function send(){let inp=document.getElementById('inp'),txt=inp.value.trim(),im=document.getElementById('img').files[0],pd=document.getElementById('pdf').files[0];if(!txt&&!im&&!pd)return;inp.value='';inp.placeholder='اطلب أي شيء من Mustafa AI...';add(txt||(im?'[صورة]':'[ملف PDF]'),'user');let ld=add('⏳ الروبوتات الذكية تعمل على طلبك...','ai');let fd=new FormData();fd.append('msg',txt||'حلل المحتوى المرفق بالتفصيل');fd.append('room',ROOM);if(im){fd.append('image',im);document.getElementById('img').value=''}if(pd){fd.append('pdf',pd);document.getElementById('pdf').value=''}let r=await fetch('/chat',{method:'POST',body:fd});let d=await r.json();renderMD(ld,d.reply);let sb=document.createElement('button');sb.textContent='🔊 استماع';sb.style.cssText='padding:3px 8px;font-size:11px;margin-top:6px';sb.onclick=()=>speak(d.reply);ld.appendChild(sb);if(window.autoSpk){window.autoSpk=false;speak(d.reply)}if(d.image){let im2=document.createElement('img');im2.src=d.image;ld.appendChild(im2)}if(d.video){let vd=document.createElement('video');vd.controls=true;vd.src=d.video;ld.appendChild(vd)}chat.scrollTop=999999}
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js');
"""

HTML_UI = BODY + S_OPEN + JS + S_CLOSE + "</body></html>"
