HTML_UI = """<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Mustafa AI - المساعد الذكي</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;font-family:system-ui,-apple-system,sans-serif}
body{background:#0b1120;color:#f8fafc;height:100dvh;display:flex;flex-direction:column;overflow:hidden}
header{background:#0f172a;border-bottom:1px solid #1e293b;padding:12px 16px;display:flex;align-items:center;justify-content:space-between;z-index:10}
.h-title{font-size:17px;font-weight:bold;color:#38bdf8;display:flex;align-items:center;gap:8px}
.badge{background:#0284c7;color:#fff;font-size:11px;padding:2px 8px;border-radius:99px}
.btn-top{background:#1e293b;color:#38bdf8;border:1px solid #334155;padding:6px 11px;border-radius:8px;font-size:13px;cursor:pointer;font-weight:bold}
#sidebar{position:fixed;top:0;right:-280px;width:270px;height:100%;background:#0f172a;border-left:1px solid #1e293b;z-index:100;transition:0.3s;padding:16px;display:flex;flex-direction:column;gap:10px}
#sidebar.open{right:0}
.overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,0.6);z-index:90}
.overlay.open{display:block}
.room-link{display:block;padding:10px;background:#1e293b;color:#e2e8f0;text-decoration:none;border-radius:8px;font-size:14px}
.room-link.active{background:#0284c7;color:#fff;font-weight:bold}
#chat{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:14px}
.msg{max-width:85%;padding:12px 15px;border-radius:16px;line-height:1.6;font-size:15px;word-wrap:break-word;white-space:pre-wrap}
.user{align-self:flex-start;background:#0284c7;color:#fff;border-bottom-right-radius:4px}
.ai{align-self:flex-end;background:#1e293b;color:#f1f5f9;border:1px solid #334155;border-bottom-left-radius:4px}
.msg img,.msg video{max-width:100%;border-radius:12px;margin-top:8px;display:block;cursor:pointer;transition:transform 0.2s}
.msg img:hover,.msg video:hover{transform:scale(1.02)}
.tts-btn{background:#334155;color:#cbd5e1;border:none;padding:4px 10px;border-radius:6px;font-size:12px;margin-top:8px;cursor:pointer}
form#bar{background:#0f172a;border-top:1px solid #1e293b;padding:10px 12px;display:flex;align-items:center;gap:8px}
#msgInput{flex:1;background:#1e293b;color:#fff;border:1px solid #334155;border-radius:12px;padding:11px 14px;font-size:15px;outline:none}
.icon-btn{background:#1e293b;color:#94a3b8;border:1px solid #334155;width:42px;height:42px;border-radius:12px;font-size:18px;cursor:pointer;display:flex;align-items:center;justify-content:center}
#sendBtn{background:#0284c7;color:#fff;border:none;padding:0 18px;height:42px;border-radius:12px;font-weight:bold;font-size:15px;cursor:pointer}
#fileBadge{display:none;background:#1e293b;color:#38bdf8;font-size:12px;padding:4px 12px;text-align:center;border-top:1px solid #334155}

/* Lightbox Modal */
#lightboxModal{display:none;position:fixed;inset:0;background:rgba(0,0,0,0.92);z-index:9999;align-items:center;justify-content:center;padding:20px}
#lightboxModal img,#lightboxModal video{max-width:95vw;max-height:85vh;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,0.8)}
#lightboxClose{position:absolute;top:20px;right:25px;background:#dc2626;color:#fff;border:none;width:40px;height:40px;border-radius:50%;font-size:20px;cursor:pointer;font-weight:bold}
</style>
</head>
<body>
<header>
  <div style="display:flex;align-items:center;gap:10px">
    <button class="btn-top" onclick="toggleSide()">☰</button>
    <div class="h-title">Mustafa AI <span class="badge">👑 المالك</span></div>
  </div>
  <div style="display:flex;gap:8px">
    <button class="btn-top" onclick="openGallery()">🖼️ المعرض</button>
    <a href="/?room={{ cur_room }}" class="btn-top" style="text-decoration:none">🔄</a>
  </div>
</header>

<div class="overlay" id="overlay" onclick="toggleSide()"></div>
<aside id="sidebar">
  <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:1px solid #1e293b">
    <strong style="color:#38bdf8">👑 أهلاً يا {{ user }}</strong>
    <button class="btn-top" onclick="toggleSide()">✕</button>
  </div>
  <a href="/?room=999" class="room-link" style="background:#059669;color:#fff;text-align:center">+ محادثة جديدة</a>
  <div style="flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:6px">
    {% for r in rooms %}
      <a href="/?room={{ r[0] }}" class="room-link {% if r[0]==cur_room %}active{% endif %}">💬 {{ r[1] }}</a>
    {% endfor %}
  </div>
</aside>

<!-- Lightbox Modal for Fullscreen Instant View -->
<div id="lightboxModal" onclick="closeLightbox(event)">
  <button id="lightboxClose" onclick="closeLightbox(event)">✕</button>
  <div id="lightboxContent" style="display:flex;align-items:center;justify-content:center;width:100%;height:100%"></div>
</div>

<div id="galleryModal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.88);z-index:200;padding:16px;overflow-y:auto">
  <div style="max-width:700px;margin:10px auto;background:#0f172a;border:1px solid #1e293b;border-radius:16px;padding:16px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <h3 style="color:#38bdf8">🖼️ معرض الصور والفيديوهات</h3>
      <button class="btn-top" style="background:#dc2626;color:#fff;border:none" onclick="document.getElementById('galleryModal').style.display='none'">✕ إغلاق</button>
    </div>
    <div id="galleryGrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px"></div>
  </div>
</div>

<main id="chat">
  {% if not hist %}
    <div class="msg ai">أهلاً بك يا مصطفى 👑! أنا جاهز لتنفيذ أوامرك البرمجية، إدارة مدونتك، وتصميم الصور والفيديوهات فوراً.</div>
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

<div id="fileBadge"></div>
<form id="bar" onsubmit="sendMsg(event)">
  <input type="hidden" id="roomId" value="{{ cur_room }}">
  <input type="file" id="imgFile" accept="image/*" hidden onchange="showAttached()">
  <input type="file" id="pdfFile" accept=".pdf" hidden onchange="showAttached()">
  <button type="button" class="icon-btn" onclick="document.getElementById('imgFile').click()" title="إرفاق صورة">🖼️</button>
  <button type="button" class="icon-btn" onclick="document.getElementById('pdfFile').click()" title="إرفاق PDF">📄</button>
  <input id="msgInput" placeholder="اكتب أمرك أو طلب التطوير هنا..." autocomplete="off">
  <button type="submit" id="sendBtn">إرسال</button>
</form>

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
    grid.innerHTML = '<p style="color:#94a3b8;grid-column:1/-1;text-align:center;padding:20px">لا توجد صور أو فيديوهات في هذه المحادثة بعد.</p>';
  }
  imgs.forEach((im, i) => {
    grid.innerHTML += `<div style="background:#1e293b;border-radius:10px;overflow:hidden"><img src="${im.src}" style="width:100%;height:140px;object-fit:cover" onclick="openLightbox('image', '${im.src}')"><a href="${im.src}" download="img_${i+1}.png" target="_blank" style="display:block;text-align:center;padding:6px;background:#0284c7;color:#fff;text-decoration:none;font-size:12px">⬇️ تحميل</a></div>`;
  });
  vids.forEach((vd, i) => {
    grid.innerHTML += `<div style="background:#1e293b;border-radius:10px;overflow:hidden"><video src="${vd.src}" style="width:100%;height:140px" onclick="openLightbox('video', '${vd.src}')"></video><a href="${vd.src}" download="vid_${i+1}.mp4" target="_blank" style="display:block;text-align:center;padding:6px;background:#059669;color:#fff;text-decoration:none;font-size:12px">⬇️ تحميل</a></div>`;
  });
  document.getElementById('galleryModal').style.display = 'block';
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

  const aiBubble = appendBubble('ai', '⏳ جاري المعالجة...');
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
"""
