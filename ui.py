S_OPEN = "<" + "script>"
S_CLOSE = "<" + "/script>"
BR = "<" + "br>"

BODY = """<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mustafa AI Pro</title><link rel="manifest" href="/manifest.json">""" + S_OPEN.replace(">", ' src="https://cdn.jsdelivr.net/npm/marked/marked.min.js">') + S_CLOSE + """<style>
*{box-sizing:border-box}body{background:#141414;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;display:flex;flex-direction:column;height:100dvh;overflow:hidden}
header{background:#141414;padding:12px 16px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #222;height:60px}
.header-title{font-size:16px;font-weight:bold;color:#fff;text-align:center;flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:0 10px}
.header-btn{background:transparent;border:none;color:#e2e8f0;font-size:20px;cursor:pointer;padding:6px;display:flex;align-items:center;justify-content:center}
#sb{position:fixed;top:0;right:-300px;width:280px;height:100%;background:#181818;border-left:1px solid #2a2a2a;z-index:100;transition:.25s;padding:16px;overflow-y:auto;display:flex;flex-direction:column;gap:12px}
#sb.open{right:0}#ov{display:none;position:fixed;inset:0;background:rgba(0,0,0,.7);z-index:90}#ov.open{display:block}
.card{background:#1f1f1f;padding:12px;border-radius:12px;border:1px solid #2a2a2a}
.sb-in{width:100%;background:#141414;border:1px solid #333;color:#fff;padding:9px;border-radius:8px;margin-top:6px;font-size:13px}
.rm{display:flex;justify-content:space-between;align-items:center;background:#1f1f1f;color:#cbd5e1;padding:8px 10px;border-radius:8px;font-size:13px;text-decoration:none;margin-top:6px}.act{background:#2563eb;color:#fff}
.bot-btn{width:100%;text-align:right;background:#1f1f1f;border:1px solid #2a2a2a;color:#e2e8f0;padding:8px;border-radius:8px;margin-top:6px;cursor:pointer;font-size:12px}
#chat{flex:1;overflow-y:auto;padding:16px 16px 160px 16px;display:flex;flex-direction:column;gap:14px}
.msg{max-width:88%;padding:14px 16px;border-radius:16px;line-height:1.7;word-wrap:break-word}
.user{background:#2563eb;align-self:flex-start;white-space:pre-wrap}.ai{background:#1f1f1f;align-self:flex-end;border:1px solid #2a2a2a;width:90%}
.ai h1,.ai h2,.ai h3{color:#38bdf8;margin:8px 0 4px 0}.ai table{width:100%;border-collapse:collapse;margin:8px 0;font-size:13px}.ai th,.ai td{border:1px solid #334155;padding:6px;text-align:right}.ai th{background:#161e2e}
pre{background:#0d0d0d;padding:10px;border-radius:10px;overflow-x:auto;direction:ltr;text-align:left;border:1px solid #2a2a2a;position:relative}
img,video{max-width:100%;border-radius:12px;margin-top:8px}

/* Floating Input Box */
.floating-box-container{position:fixed;bottom:12px;left:12px;right:12px;z-index:80;display:flex;justify-content:center}
.floating-box{width:100%;max-width:760px;background:#212121;border-radius:24px;border:1px solid #2f2f2f;padding:12px 14px;display:flex;flex-direction:column;gap:10px;box-shadow:0 10px 25px rgba(0,0,0,0.5)}
.preview-area{display:flex;gap:8px;flex-wrap:wrap;max-height:100px;overflow-y:auto}
.preview-item{display:flex;align-items:center;gap:6px;background:#181818;padding:4px 8px;border-radius:8px;font-size:11px;border:1px solid #333}
.preview-thumb{width:60px;height:60px;border-radius:8px;object-fit:cover;border:1px solid #444}
.preview-thumb-wrap{position:relative;display:inline-flex;align-items:center}
.preview-thumb-wrap .del-btn{position:absolute;top:-6px;right:-6px;background:#ef4444;color:#fff;border:none;border-radius:50%;width:20px;height:20px;font-size:11px;cursor:pointer;display:flex;align-items:center;justify-content:center}

.input-main-row{display:flex;align-items:center;gap:8px}
textarea, input[type=text]{flex:1;background:transparent;border:none;color:#fff;font-size:14px;outline:none;resize:none;max-height:100px;font-family:inherit}
.input-bottom-row{display:flex;justify-content:space-between;align-items:center;border-top:1px solid rgba(255,255,255,0.06);padding-top:8px}
.input-left-tools{display:flex;align-items:center;gap:8px}
.input-right-tools{display:flex;align-items:center;gap:8px}

/* Plus Popup Menu */
.popup-menu{position:absolute;bottom:75px;right:12px;background:#252525;border:1px solid #333;border-radius:16px;padding:8px;display:flex;flex-direction:column;gap:4px;box-shadow:0 8px 20px rgba(0,0,0,0.6);z-index:95;display:none}
.popup-menu.show{display:flex}
.popup-item{display:flex;align-items:center;gap:8px;background:transparent;border:none;color:#e2e8f0;padding:8px 12px;border-radius:10px;cursor:pointer;font-size:13px;text-align:right;width:100%}
.popup-item:hover{background:#333}

/* Pill badge & Buttons */
.pill-badge{background:#181818;border:1px solid #333;color:#e2e8f0;padding:6px 12px;border-radius:16px;font-size:12px;cursor:pointer;display:inline-flex;align-items:center;gap:5px}
.circle-plus{width:36px;height:36px;border-radius:50%;background:#2f2f2f;border:none;color:#fff;display:flex;align-items:center;justify-content:center;font-size:18px;cursor:pointer}
.circle-send{width:40px;height:40px;border-radius:50%;background:#2563eb;border:none;color:#fff;display:flex;align-items:center;justify-content:center;font-size:18px;cursor:pointer;transition:.2s}
.circle-send.stop{background:#dc2626}
.mic-btn{background:transparent;border:none;color:#94a3b8;font-size:18px;cursor:pointer;padding:4px}
.mic-btn:hover{color:#fff}

/* Animated status indicator */
.status-indicator{display:inline-flex;align-items:center;gap:8px;color:#38bdf8;font-size:13px;padding:6px 12px;background:rgba(56,189,248,0.1);border-radius:10px;border:1px solid rgba(56,189,248,0.2);margin-bottom:6px}
.dot-flashing{display:inline-flex;gap:4px}
.dot-flashing span{width:6px;height:6px;background:#38bdf8;border-radius:50%;animation:flash 1s infinite alternate}
.dot-flashing span:nth-child(2){animation-delay:0.3s}
.dot-flashing span:nth-child(3){animation-delay:0.6s}
@keyframes flash{0%{opacity:0.2}100%{opacity:1}}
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
  <button class="header-btn" onclick="tgl()">☰</button>
  <div class="header-title">المحادثة الحالية</div>
  <div style="display:flex;gap:6px;align-items:center;">
    <a href="/gallery" class="header-btn" title="معرض الصور والفيديو" style="text-decoration:none;font-size:16px;background:#1e40af;border-radius:8px;padding:4px 8px;color:#fff;">📂 المعرض</a>
    <button class="header-btn" onclick="newRoom()" title="محادثة جديدة">➕</button>
  </div>
</header>

<div id="chat">
  <div class="msg ai">أهلاً بك يا **{{user}}**! أنا جاهز بجميع قدراتي: البحث الحي 🌐، قراءة الروابط وملفات PDF 📄، تحليل الصور 📷، التصميم والكتابة على الصور 🎨، وصناعة الفيديو الناطق 🎬.</div>
  {% for m in hist %}<div class="msg {{m[0]}}">{{m[1]}}{% if m[2]=='image' %}""" + BR + """<img src="{{m[3]}}">{% elif m[2]=='video' %}""" + BR + """<video controls src="{{m[3]}}"></video>{% endif %}</div>{% endfor %}
</div>

<!-- Rounded Floating Box Container -->
<div class="floating-box-container" style="position:relative;">
  <div class="popup-menu" id="popupMenu">
    <button class="popup-item" onclick="triggerFile('img')">📷 صورة</button>
    <button class="popup-item" onclick="triggerFile('pdf')">📄 ملف PDF</button>
    <button class="popup-item" onclick="useBot('ترجم النص التالي بدقة واحترأفية مع مراعاة السياق: ')">🌐 ترجمة</button>
    <button class="popup-item" onclick="useBot('اكتب لي مقالاً احترافياً متوافقاً مع SEO ومنسقاً بعناوين رئيسية وفرعية وجداول حول: ')">📝 مقال SEO</button>
  </div>

  <div class="floating-box">
    <div class="preview-area" id="previewArea" style="display:none"></div>
    <div class="input-main-row">
      <textarea id="inp" placeholder="اكتب رسالتك هنا..." rows="1" oninput="autoGrow(this)"></textarea>
    </div>
    <div class="input-bottom-row">
      <div class="input-right-tools" style="position:relative;">
        <button class="circle-plus" onclick="togglePopup(event)">+</button>
        <div class="pill-badge" onclick="toggleMode()" id="modeBtn">⚡ فوري</div>
      </div>
      <div class="input-left-tools">
        <button class="mic-btn" onclick="mic()" title="تسجيل صوتي">🎙️</button>
        <button class="circle-send" id="sendBtn" onclick="send()">↑</button>
      </div>
    </div>
  </div>
</div>

<input type="file" id="img" accept="image/*" hidden onchange="handleImageSelect(event)">
<input type="file" id="pdf" accept=".pdf,.txt" hidden onchange="handleFileSelect('pdf')">
"""

JS = """
const ROOM={{cur_room}},chat=document.getElementById('chat');chat.scrollTop=999999;
let currentMode = 'fast'; // 'fast' or 'deep'
let isWaiting = false;
let abortController = null;
let compressedImageBlob = null;
let currentPdfFile = null;

function tgl(){document.getElementById('sb').classList.toggle('open');document.getElementById('ov').classList.toggle('open')}
function togglePopup(e){e.stopPropagation();document.getElementById('popupMenu').classList.toggle('show')}
document.addEventListener('click',()=>document.getElementById('popupMenu').classList.remove('show'));

function triggerFile(id){document.getElementById(id).click();document.getElementById('popupMenu').classList.remove('show')}

function handleImageSelect(event){
  let file = event.target.files[0];
  if(!file) return;
  
  let reader = new FileReader();
  reader.onload = function(e){
    let img = new Image();
    img.onload = function(){
      let canvas = document.createElement('canvas');
      let maxW = 800;
      let w = img.width;
      let h = img.height;
      if(w > maxW){
        h = Math.round((h * maxW) / w);
        w = maxW;
      }
      canvas.width = w;
      canvas.height = h;
      let ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0, w, h);
      canvas.toBlob(function(blob){
        compressedImageBlob = blob;
        let url = URL.createObjectURL(blob);
        updatePreview();
      }, 'image/jpeg', 0.8);
    }
    img.src = e.target.result;
  }
  reader.readAsDataURL(file);
}

function handleFileSelect(type){
  let inp = document.getElementById(type);
  if(inp.files && inp.files[0]){
    currentPdfFile = inp.files[0];
    updatePreview();
  }
}

function updatePreview(){
  let prev = document.getElementById('previewArea');
  let html = '';
  
  if(compressedImageBlob){
    let imgUrl = URL.createObjectURL(compressedImageBlob);
    html += `<div class="preview-thumb-wrap"><img src="${imgUrl}" class="preview-thumb"><button class="del-btn" onclick="clearImage()">✕</button></div>`;
  }
  
  if(currentPdfFile){
    html += `<div class="preview-item"><span>📄 ${currentPdfFile.name}</span><span style="cursor:pointer;color:#ef4444" onclick="clearPdf()">✕</span></div>`;
  }
  
  if(html){
    prev.style.display = 'flex';
    prev.innerHTML = html;
  } else {
    prev.style.display = 'none';
    prev.innerHTML = '';
  }
}

function clearImage(){
  compressedImageBlob = null;
  document.getElementById('img').value = '';
  updatePreview();
}

function clearPdf(){
  currentPdfFile = null;
  document.getElementById('pdf').value = '';
  updatePreview();
}

function toggleMode(){
  let btn = document.getElementById('modeBtn');
  if(currentMode === 'fast'){
    currentMode = 'deep';
    btn.innerHTML = '🧠 تفكير عميق';
    btn.style.borderColor = '#7c3aed';
    btn.style.color = '#c084fc';
  } else {
    currentMode = 'fast';
    btn.innerHTML = '⚡ فوري';
    btn.style.borderColor = '#333';
    btn.style.color = '#e2e8f0';
  }
}

function autoGrow(el){
  el.style.height = 'auto';
  el.style.height = (el.scrollHeight) + 'px';
}

function useBot(p){let i=document.getElementById('inp');i.value=p;i.focus();autoGrow(i)}
async function login(){let u=document.getElementById('em').value.trim(),p=document.getElementById('pw').value.trim();if(!p)return alert('أدخل كلمة المرور');let r=await fetch('/auth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({u:u||'mustafa',p:p})});let d=await r.json();if(d.ok)location.reload();else alert(d.msg||'خطأ')}
async function redeem(){let c=document.getElementById('cd').value.trim();if(!c)return;let r=await fetch('/redeem',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:c})});let d=await r.json();alert(d.msg);if(d.ok)location.reload()}
async function newRoom(){let t=prompt('عنوان المحادثة الجديدة:');if(!t)return;let r=await fetch('/room',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:t})});let d=await r.json();location.href='/?room='+d.id}
async function delRoom(id){if(!confirm('حذف هذه المحادثة؟'))return;await fetch('/room?id='+id,{method:'DELETE'});location.href='/'}

function mic(){let S=window.SpeechRecognition||window.webkitSpeechRecognition;if(!S)return alert('غير مدعوم');let rec=new S();rec.lang='ar-SA';rec.onresult=e=>{document.getElementById('inp').value=e.results[0][0].transcript;window.autoSpk=true;send()};rec.start()}
async function speak(t){let r=await fetch('/tts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})});let d=await r.json();new Audio(d.url).play()}

function renderMD(el,txt){if(window.marked)el.innerHTML=marked.parse(txt);else el.textContent=txt;el.querySelectorAll('pre').forEach(p=>{let b=document.createElement('button');b.textContent='نسخ';b.style.cssText='position:absolute;top:6px;right:6px;padding:2px 7px;font-size:11px;background:#333;color:#fff;border:none;border-radius:4px;cursor:pointer';b.onclick=()=>navigator.clipboard.writeText(p.innerText.replace(/^نسخ\\n?/,''));p.appendChild(b.cloneNode(true))})}
document.querySelectorAll('.msg.ai').forEach(el=>renderMD(el,el.textContent));

function add(t,c){let d=document.createElement('div');d.className='msg '+c;d.textContent=t;chat.appendChild(d);chat.scrollTop=999999;return d}

async function send(){
  let inp = document.getElementById('inp'), txt = inp.value.trim();
  
  if(isWaiting){
    if(abortController) abortController.abort();
    resetSendButton();
    return;
  }

  if(!txt && !compressedImageBlob && !currentPdfFile) return;

  inp.value = ''; inp.style.height = 'auto';
  
  let hasImg = compressedImageBlob;
  let hasPdf = currentPdfFile;

  add(txt || (hasImg?'[صورة]':'[ملف PDF]'), 'user');

  // Animated status indicator
  let ld = document.createElement('div');
  ld.className = 'msg ai';
  ld.innerHTML = `<div class="status-indicator"><span>⏳ تم استلام أمرك بنجاح</span><div class="dot-flashing"><span></span><span></span><span></span></div></div>`;
  chat.appendChild(ld);
  chat.scrollTop = 999999;

  setWaitingState(true);

  let fd = new FormData();
  fd.append('msg', txt || 'حلل المحتوى المرفق بالتفصيل');
  fd.append('room', ROOM);
  fd.append('mode', currentMode);
  if(compressedImageBlob) fd.append('image', compressedImageBlob, 'image.jpg');
  if(currentPdfFile) fd.append('pdf', currentPdfFile);

  clearImage();
  clearPdf();

  abortController = new AbortController();

  try {
    let r = await fetch('/chat',{method:'POST',body:fd, signal: abortController.signal});
    let d = await r.json();
    
    ld.innerHTML = '';
    renderMD(ld, d.reply);

    let sb = document.createElement('button');
    sb.textContent = '🔊 استماع';
    sb.style.cssText = 'padding:4px 10px;font-size:11px;margin-top:8px;background:#333;color:#fff;border:none;border-radius:6px;cursor:pointer;display:block';
    sb.onclick = () => speak(d.reply);
    ld.appendChild(sb);

    if(window.autoSpk){ window.autoSpk = false; speak(d.reply); }
    if(d.image){ let im2 = document.createElement('img'); im2.src = d.image; ld.appendChild(im2); }
    if(d.video){ let vd = document.createElement('video'); vd.controls = true; vd.src = d.video; ld.appendChild(vd); }
  } catch(err) {
    if(err.name === 'AbortError'){
      ld.innerHTML = '<span style="color:#ef4444">⚠️ تم إيقاف الطلب.</span>';
    } else {
      ld.innerHTML = '<span style="color:#ef4444">⚠️ حدث خطأ أثناء الاتصال.</span>';
    }
  } finally {
    setWaitingState(false);
    chat.scrollTop = 999999;
  }
}

function setWaitingState(waiting){
  isWaiting = waiting;
  let btn = document.getElementById('sendBtn');
  if(waiting){
    btn.textContent = '■';
    btn.classList.add('stop');
  } else {
    resetSendButton();
  }
}

function resetSendButton(){
  isWaiting = false;
  let btn = document.getElementById('sendBtn');
  btn.textContent = '↑';
  btn.classList.remove('stop');
}

// Polling script for /job_status automatically every 4 seconds when status message appears
setInterval(async () => {
  try {
    let indicators = document.querySelectorAll('.status-indicator');
    if(indicators.length > 0) {
      let res = await fetch('/job_status');
      let data = await res.json();
      if(data && data.status && data.status !== 'waiting' && data.status !== 'processing') {
        // Find the parent .msg.ai and update it
        indicators.forEach(ind => {
          let msgEl = ind.closest('.msg.ai');
          if(msgEl) {
            msgEl.innerHTML = '';
            renderMD(msgEl, data.reply || data.status);
            if(data.image){ let im2 = document.createElement('img'); im2.src = data.image; msgEl.appendChild(im2); }
            if(data.video){ let vd = document.createElement('video'); vd.controls = true; vd.src = data.video; msgEl.appendChild(vd); }
            chat.scrollTop = 999999;
          }
        });
        resetSendButton();
      }
    }
  } catch(e) {}
}, 4000);

if('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
"""

HTML_UI = BODY + S_OPEN + JS + S_CLOSE + "</body></html>"
