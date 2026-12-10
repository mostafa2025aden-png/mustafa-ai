HTML_UI = '''<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Mustafa AI - الذكاء الفائق</title>
<style>
:root{
  --bg-app:#090d16;
  --bg-sidebar:#0e1626;
  --bg-card:#141f36;
  --border-color:#1e293b;
  --text-main:#f1f5f9;
  --text-muted:#94a3b8;
  --accent:#38bdf8;
  --user-bg:#0284c7;
  --ai-bg:#141f36;
}
* { box-sizing: border-box; margin: 0; padding: 0; font-family: system-ui, -apple-system, sans-serif; }
body { background: var(--bg-app); color: var(--text-main); height: 100dvh; display: flex; flex-direction: column; overflow: hidden; }

header {
  background: var(--bg-sidebar);
  border-bottom: 1px solid var(--border-color);
  padding: 12px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  z-index: 10;
}
.h-title { font-size: 18px; font-weight: 800; color: #fff; display: flex; align-items: center; gap: 8px; }
.badge { background: #0284c7; color: #fff; font-size: 11px; padding: 3px 10px; border-radius: 99px; font-weight: bold; }
.btn-top { background: var(--bg-card); color: var(--accent); border: 1px solid var(--border-color); padding: 7px 12px; border-radius: 10px; font-size: 13px; cursor: pointer; font-weight: 600; display: flex; align-items: center; gap: 6px; }
.btn-top:hover { border-color: var(--accent); background: #1a2744; }

#sidebar {
  position: fixed; top: 0; right: -300px; width: 280px; height: 100%;
  background: var(--bg-sidebar); border-left: 1px solid var(--border-color);
  z-index: 100; transition: 0.35s ease;
  padding: 16px; display: flex; flex-direction: column; gap: 12px;
  box-shadow: -10px 0 30px rgba(0,0,0,0.5);
}
#sidebar.open { right: 0; }
.overlay { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.7); z-index: 90; }
.overlay.open { display: block; }
.new-chat-btn { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 11px; background: #0284c7; color: #fff; text-decoration: none; border-radius: 12px; font-weight: bold; font-size: 14px; }
.room-link { display: flex; align-items: center; gap: 10px; padding: 11px 14px; background: var(--bg-card); color: var(--text-main); text-decoration: none; border-radius: 10px; font-size: 14px; border: 1px solid transparent; }
.room-link:hover { background: #1a2744; }
.room-link.active { background: rgba(2,132,199,0.2); color: var(--accent); border-color: #0284c7; font-weight: bold; }

#chat { flex: 1; overflow-y: auto; padding: 20px; display: flex; flex-direction: column; gap: 20px; max-width: 900px; width: 100%; margin: 0 auto; }
.msg { max-width: 88%; padding: 14px 18px; border-radius: 16px; line-height: 1.7; font-size: 15px; word-wrap: break-word; white-space: pre-wrap; box-shadow: 0 4px 20px rgba(0,0,0,0.15); }
.user { align-self: flex-start; background: var(--user-bg); color: #fff; border-bottom-right-radius: 4px; }
.ai { align-self: flex-end; background: var(--ai-bg); color: var(--text-main); border: 1px solid var(--border-color); border-bottom-left-radius: 4px; width: 100%; }
.msg img, .msg video { max-width: 100%; border-radius: 12px; margin-top: 10px; display: block; cursor: pointer; }
.tts-btn { background: #1e293b; color: var(--accent); border: 1px solid var(--border-color); padding: 5px 12px; border-radius: 8px; font-size: 12px; margin-top: 10px; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; font-weight: 600; }
.tts-btn:hover { background: #2a3b5c; }

.input-container { background: var(--bg-sidebar); border-top: 1px solid var(--border-color); padding: 14px 18px; display: flex; flex-direction: column; gap: 10px; max-width: 900px; width: 100%; margin: 0 auto; border-radius: 20px 20px 0 0; }
form#bar { display: flex; align-items: center; gap: 10px; background: var(--bg-app); border: 1px solid var(--border-color); border-radius: 16px; padding: 6px 10px; }
form#bar:focus-within { border-color: var(--accent); }
#msgInput { flex: 1; background: transparent; color: #fff; border: none; padding: 10px 12px; font-size: 15px; outline: none; }
.icon-btn { background: transparent; color: var(--text-muted); border: none; width: 38px; height: 38px; border-radius: 10px; font-size: 18px; cursor: pointer; display: flex; align-items: center; justify-content: center; }
.icon-btn:hover { color: var(--accent); background: var(--bg-card); }
#sendBtn { background: #0284c7; color: #fff; border: none; padding: 0 20px; height: 40px; border-radius: 12px; font-weight: bold; font-size: 15px; cursor: pointer; }
#fileBadge { display: none; background: var(--bg-card); color: var(--accent); font-size: 12px; padding: 6px 14px; border-radius: 8px; border: 1px solid var(--border-color); }

.quick-prompts { display: flex; gap: 8px; overflow-x: auto; padding: 2px 4px; white-space: nowrap; scrollbar-width: none; }
.quick-prompts::-webkit-scrollbar { display: none; }
.q-chip { background: var(--bg-card); color: var(--text-muted); border: 1px solid var(--border-color); padding: 5px 12px; border-radius: 99px; font-size: 12px; cursor: pointer; flex-shrink: 0; font-weight: 500; }
.q-chip:hover { color: var(--accent); border-color: var(--accent); }

#lightboxModal{display:none;position:fixed;inset:0;background:rgba(0,0,0,0.95);z-index:9999;align-items:center;justify-content:center;padding:20px}
#lightboxModal img,#lightboxModal video{max-width:95vw;max-height:88vh;border-radius:14px}
#lightboxClose{position:absolute;top:25px;right:30px;background:#dc2626;color:#fff;border:none;width:42px;height:42px;border-radius:50%;font-size:20px;cursor:pointer;font-weight:bold}
</style>
</head>
<body>
<header>
  <div style="display:flex;align-items:center;gap:12px">
    <button class="btn-top" onclick="toggleSide()">☰ القائمة</button>
    <div class="h-title">Mustafa AI <span class="badge">👑 الفائق</span></div>
  </div>
  <div style="display:flex;gap:8px">
    <button class="btn-top" onclick="openGallery()">🖼️ المعرض</button>
    <a href="/?room={{ cur_room }}" class="btn-top" style="text-decoration:none">🔄 تحديث</a>
  </div>
</header>

<div class="overlay" id="overlay" onclick="toggleSide()"></div>
<aside id="sidebar">
  <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:12px;border-bottom:1px solid var(--border-color)">
    <strong style="color:var(--accent);font-size:16px">👑 أهلاً يا {{ user }}</strong>
    <button class="btn-top" onclick="toggleSide()">✕</button>
  </div>
  <a href="/?room=999" class="new-chat-btn">＋ محادثة جديدة</a>
  <div style="flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:6px">
    {% for r in rooms %}
      <a href="/?room={{ r[0] }}" class="room-link {% if r[0]==cur_room %}active{% endif %}">💬 {{ r[1] }}</a>
    {% endfor %}
  </div>
</aside>

<div id="lightboxModal" onclick="closeLightbox(event)">
  <button id="lightboxClose" onclick="closeLightbox(event)">✕</button>
  <div id="lightboxContent" style="display:flex;align-items:center;justify-content:center;width:100%;height:100%"></div>
</div>

<div id="galleryModal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.9);z-index:200;padding:20px;overflow-y:auto">
  <div style="max-width:800px;margin:20px auto;background:var(--bg-sidebar);border:1px solid var(--border-color);border-radius:20px;padding:20px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
      <h3 style="color:var(--accent)">🖼️ معرض الصور وفيديوهات الذكاء الاصطناعي</h3>
      <button class="btn-top" style="background:#dc2626;color:#fff;border:none" onclick="document.getElementById('galleryModal').style.display='none'">✕ إغلاق</button>
    </div>
    <div id="galleryGrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px"></div>
  </div>
</div>

<main id="chat">
  {% if not hist %}
    <div class="msg ai">
      <div style="font-weight:bold;color:var(--accent);margin-bottom:6px">أهلاً بك يا مصطفى 👑</div>
      أنا نظام الذكاء الفائق الخاص بك. تم تطوير الواجهة لتصبح بمستوى عمالقة الذكاء الاصطناعي مع دعم الأوامر البرمجية المباشرة، إدارة المدونة، وتوليد الوسائط المتعددة. كيف أخدمك اليوم؟
    </div>
  {% endif %}
  {% for sender, text, mtype, murl in hist %}
    <div class="msg {{ sender }}">
      <div>{{ text }}</div>
      {% if mtype == 'image' and murl %}
        <img src="{{ murl }}" loading="lazy" onclick="openLightbox('image', '{{ murl }}')">
      {% elif mtype == 'video' and murl %}
        <video src="{{ murl }}" controls onclick="openLightbox('video', '{{ murl }}')"></video>
      {% endif %}
      {% if sender == 'ai' %}
        <button class="tts-btn" onclick="speakText(this)">🔊 استماع</button>
      {% endif %}
    </div>
  {% endfor %}
</main>

<div class="input-container">
  <div class="quick-prompts">
    <div class="q-chip" onclick="quickSend('افحص مدونتي واعطيني تقرير شامل')">📊 فحص المدونة</div>
    <div class="q-chip" onclick="quickSend('اكتب مقال تقني جديد وانشره في بلوجر')">✍️ كتابة مقال بلوجر</div>
    <div class="q-chip" onclick="quickSend('حدث أسعار الذهب الآن وانشرها في المدونة')">🪙 تحديث أسعار الذهب</div>
    <div class="q-chip" onclick="quickSend('صمم صورة احترافية لمقال تقني حديث')">🎨 تصميم صورة AI</div>
  </div>
  <div id="fileBadge"></div>
  <form id="bar" onsubmit="sendMsg(event)">
    <input type="hidden" id="roomId" value="{{ cur_room }}">
    <input type="file" id="imgFile" accept="image/*" hidden onchange="showAttached()">
    <input type="file" id="pdfFile" accept=".pdf" hidden onchange="showAttached()">
    <button type="button" class="icon-btn" onclick="document.getElementById('imgFile').click()" title="إرفاق صورة">🖼️</button>
    <button type="button" class="icon-btn" onclick="document.getElementById('pdfFile').click()" title="إرفاق PDF">📄</button>
    <input id="msgInput" placeholder="اسألني أي شيء أو اطلب تعديلاً برمجياً..." autocomplete="off">
    <button type="submit" id="sendBtn">إرسال</button>
  </form>
</div>

<script>
const chatBox = document.getElementById('chat');
chatBox.scrollTop = chatBox.scrollHeight;

function toggleSide() {
  document.getElementById('sidebar').classList.toggle('open');
  document.getElementById('overlay').classList.toggle('open');
}

function openLightbox(type, src) {
  const modal = document.getElementById('lightboxModal');
  const content = document.getElementById('lightboxContent');
  content.innerHTML = '';
  if (type === 'image') {
    const im = document.createElement('img');
    im.src = src;
    content.appendChild(im);
  } else {
    const vd = document.createElement('video');
    vd.src = src;
    vd.controls = true;
    vd.autoplay = true;
    content.appendChild(vd);
  }
  modal.style.display = 'flex';
}

function closeLightbox(e) {
  if (e.target.id === 'lightboxModal' || e.target.id === 'lightboxClose') {
    document.getElementById('lightboxModal').style.display = 'none';
    document.getElementById('lightboxContent').innerHTML = '';
  }
}

function showAttached() {
  const im = document.getElementById('imgFile').files[0];
  const pd = document.getElementById('pdfFile').files[0];
  const badge = document.getElementById('fileBadge');
  let names = [];
  if (im) names.push('🖼️ ' + im.name);
  if (pd) names.push('📄 ' + pd.name);
  badge.style.display = names.length ? 'block' : 'none';
  badge.textContent = 'المرفقات الجاهزة: ' + names.join(' | ');
}

function speakText(btn) {
  const txt = btn.parentElement.querySelector('div').innerText;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(txt);
  u.lang = 'ar-SA';
  speechSynthesis.speak(u);
}

function openGallery() {
  const grid = document.getElementById('galleryGrid');
  grid.innerHTML = '';
  const imgs = Array.from(document.querySelectorAll('#chat img'));
  const vids = Array.from(document.querySelectorAll('#chat video'));
  if (!imgs.length && !vids.length) {
    grid.innerHTML = '<p style="color:#94a3b8;grid-column:1/-1;text-align:center;padding:30px">لا توجد صور أو فيديوهات في هذه المحادثة بعد.</p>';
  }
  imgs.forEach((im, i) => {
    grid.innerHTML += `<div style="background:var(--bg-app);border-radius:12px;overflow:hidden;border:1px solid var(--border-color)"><img src="${im.src}" style="width:100%;height:140px;object-fit:cover" onclick="openLightbox('image', '${im.src}')"><a href="${im.src}" download="img_${i+1}.png" target="_blank" style="display:block;text-align:center;padding:8px;background:#0284c7;color:#fff;text-decoration:none;font-size:12px;font-weight:bold">⬇️ تحميل الصورة</a></div>`;
  });
  vids.forEach((vd, i) => {
    grid.innerHTML += `<div style="background:var(--bg-app);border-radius:12px;overflow:hidden;border:1px solid var(--border-color)"><video src="${vd.src}" style="width:100%;height:140px" onclick="openLightbox('video', '${vd.src}')"></video><a href="${vd.src}" download="vid_${i+1}.mp4" target="_blank" style="display:block;text-align:center;padding:8px;background:#059669;color:#fff;text-decoration:none;font-size:12px;font-weight:bold">⬇️ تحميل الفيديو</a></div>`;
  });
  document.getElementById('galleryModal').style.display = 'block';
}

function quickSend(txt) {
  document.getElementById('msgInput').value = txt;
  document.getElementById('sendBtn').click();
}

function appendBubble(sender, text, imgUrl, vidUrl) {
  const div = document.createElement('div');
  div.className = 'msg ' + sender;
  const content = document.createElement('div');
  content.textContent = text;
  div.appendChild(content);
  if (imgUrl) {
    const im = document.createElement('img');
    im.src = imgUrl;
    im.onclick = () => openLightbox('image', imgUrl);
    div.appendChild(im);
  }
  if (vidUrl) {
    const vd = document.createElement('video');
    vd.src = vidUrl;
    vd.controls = true;
    vd.onclick = () => openLightbox('video', vidUrl);
    div.appendChild(vd);
  }
  if (sender === 'ai') {
    const btn = document.createElement('button');
    btn.className = 'tts-btn';
    btn.textContent = '🔊 استماع';
    btn.onclick = () => speakText(btn);
    div.appendChild(btn);
  }
  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
  return content;
}

async function sendMsg(e) {
  e.preventDefault();
  const inp = document.getElementById('msgInput');
  const txt = inp.value.trim();
  const im = document.getElementById('imgFile').files[0];
  const pd = document.getElementById('pdfFile').files[0];
  if (!txt && !im && !pd) return;

  appendBubble('user', txt || '📎 ملف مرفق');
  inp.value = '';
  const fd = new FormData();
  fd.append('msg', txt);
  fd.append('room', document.getElementById('roomId').value);
  if (im) fd.append('image', im);
  if (pd) fd.append('pdf', pd);
  document.getElementById('imgFile').value = '';
  document.getElementById('pdfFile').value = '';
  showAttached();

  const aiBubble = appendBubble('ai', '⏳ جاري المعالجة والفحص...');
  try {
    const res = await fetch('/chat', { method: 'POST', body: fd });
    const data = await res.json();
    aiBubble.textContent = data.reply || 'تم التنفيذ.';
    if (data.image) {
      const i = document.createElement('img');
      i.src = data.image;
      i.onclick = () => openLightbox('image', data.image);
      aiBubble.parentElement.appendChild(i);
    }
    if (data.video) {
      const v = document.createElement('video');
      v.src = data.video;
      v.controls = true;
      v.onclick = () => openLightbox('video', data.video);
      aiBubble.parentElement.appendChild(v);
    }
    if ((data.reply || '').includes('جاري التنفيذ في الخلفية')) {
      setTimeout(() => location.reload(), 32000);
    }
  } catch (err) {
    aiBubble.textContent = '⚠️ تعذر الاتصال بالسيرفر، أعد المحاولة.';
  }
  chatBox.scrollTop = chatBox.scrollHeight;
}
</script>
</body>
</html>
'''
