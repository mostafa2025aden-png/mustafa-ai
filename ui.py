HTML_UI = r"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>Mustafa AI - الذكاء الفائق</title>
<style>
:root{--bg-app:#090d16;--bg-sidebar:#0e1626;--bg-card:#141f36;--border-color:#1e293b;--text-main:#f1f5f9;--text-muted:#94a3b8;--accent:#38bdf8;--user-bg:#0284c7;--ai-bg:#141f36}
*{box-sizing:border-box;margin:0;padding:0;font-family:system-ui,-apple-system,sans-serif}
html,body{max-width:100vw;overflow-x:hidden;background:var(--bg-app);color:var(--text-main);height:100dvh;display:flex;flex-direction:column}
header{background:var(--bg-sidebar);border-bottom:1px solid var(--border-color);padding:10px 14px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;z-index:10}
.h-title{font-size:17px;font-weight:800;color:#fff;display:flex;align-items:center;gap:6px}
.badge{background:#0284c7;color:#fff;font-size:11px;padding:2px 9px;border-radius:99px;font-weight:bold}
.btn-top{background:var(--bg-card);color:var(--accent);border:1px solid var(--border-color);padding:6px 10px;border-radius:10px;font-size:12px;cursor:pointer;font-weight:600;display:inline-flex;align-items:center;gap:5px}
#sidebar{position:fixed;top:0;right:-300px;width:285px;height:100%;background:var(--bg-sidebar);border-left:1px solid var(--border-color);z-index:100;transition:0.3s;padding:16px;display:flex;flex-direction:column;gap:10px;overflow-y:auto}
#sidebar.open{right:0}
.overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:90}
.overlay.open{display:block}
.new-chat-btn{display:block;text-align:center;padding:10px;background:#0284c7;color:#fff;text-decoration:none;border-radius:12px;font-weight:bold;font-size:14px;flex-shrink:0}
.side-section-title{font-size:11px;font-weight:700;color:var(--text-muted);margin-top:6px;padding-right:4px}
.side-action-btn{width:100%;text-align:right;padding:9px 12px;background:var(--bg-card);color:var(--text-main);border:1px solid var(--border-color);border-radius:10px;font-size:13px;cursor:pointer;display:flex;align-items:center;gap:8px;font-weight:600;transition:0.15s}
.side-action-btn:hover{border-color:var(--accent);color:var(--accent)}
.room-link{display:block;padding:10px 12px;background:var(--bg-card);color:var(--text-main);text-decoration:none;border-radius:10px;font-size:13px}
.room-link.active{background:rgba(2,132,199,0.25);color:var(--accent);border:1px solid #0284c7;font-weight:bold}
#chat{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:14px;width:100%;max-width:900px;margin:0 auto}
.msg{max-width:92%;padding:13px 16px;border-radius:16px;line-height:1.75;font-size:15px;word-wrap:break-word}
.user{align-self:flex-start;background:var(--user-bg);color:#ffffff !important;border-bottom-right-radius:4px;white-space:pre-wrap}
.ai{align-self:flex-end;background:var(--ai-bg);color:var(--text-main);border:1px solid var(--border-color);border-bottom-left-radius:4px;width:100%}
.ai h3{color:var(--accent);font-size:16px;margin:10px 0 6px}
.ai strong{color:#ffffff;font-weight:800}
.ai pre{background:#090d16;border:1px solid #334155;padding:10px;border-radius:10px;overflow-x:auto;direction:ltr;text-align:left;font-size:13px;margin:8px 0;color:#7dd3fc}
.msg img,.msg video{max-width:100%;border-radius:12px;margin-top:10px;display:block;cursor:zoom-in}
 .msg-actions{display:flex;flex-wrap:wrap;align-items:center;gap:5px;margin-top:11px;padding-top:8px;border-top:1px solid rgba(148,163,184,.14)}
.msg-action{background:transparent;color:var(--text-muted);border:1px solid transparent;border-radius:8px;padding:5px 8px;font-size:12px;cursor:pointer;display:inline-flex;align-items:center;gap:4px;min-height:30px}
.msg-action:hover{background:#1e293b;color:var(--accent);border-color:var(--border-color)}
.msg-action[aria-pressed="true"]{color:#38bdf8;background:rgba(56,189,248,.12)}
.msg-action:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.code-block{position:relative;padding-top:42px!important}.code-copy{position:absolute;top:6px;right:6px;background:#1e293b;color:var(--accent);border:1px solid var(--border-color);border-radius:7px;padding:4px 8px;font-size:11px;cursor:pointer}.code-block code{display:block;white-space:pre;overflow-x:auto}
.tts-btn{background:#1e293b;color:var(--accent);border:1px solid var(--border-color);padding:5px 11px;border-radius:8px;font-size:12px;margin-top:10px;cursor:pointer;font-weight:600}
.input-container{background:var(--bg-sidebar);border-top:1px solid var(--border-color);padding:10px 12px;display:flex;flex-direction:column;gap:8px;width:100%;max-width:900px;margin:0 auto}
form#bar{display:flex;align-items:flex-end;gap:8px;background:var(--bg-app);border:1px solid var(--border-color);border-radius:16px;padding:6px 8px}
#msgInput{flex:1;min-width:0;background:transparent;color:#ffffff;border:none;padding:8px;font-size:15px;outline:none;resize:none;max-height:120px;overflow-y:auto;line-height:1.5}
.icon-btn{background:transparent;color:var(--text-muted);border:none;width:36px;height:38px;border-radius:10px;font-size:18px;cursor:pointer;flex-shrink:0}
#sendBtn{background:#0284c7;color:#fff;border:none;padding:0 16px;height:38px;border-radius:12px;font-weight:bold;font-size:14px;cursor:pointer;flex-shrink:0}
#fileBadge{display:none;background:var(--bg-card);color:var(--accent);font-size:12px;padding:5px 10px;border-radius:8px}

/* Focused conversation-first layout */
:root{--accent:#55c7ff;--bg-app:#080d19;--bg-sidebar:#0c1527;--bg-card:#111e34;--border-color:rgba(148,163,184,.16)}
body{background:var(--bg-app)}
header{position:sticky;top:0;min-height:60px;padding:10px clamp(12px,3vw,22px);background:rgba(10,18,33,.96);border-bottom:1px solid rgba(125,180,220,.13)}
.h-title{letter-spacing:.2px}.h-title:before{content:"✦";display:grid;place-items:center;width:30px;height:30px;border-radius:10px;background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;font-size:17px}
.btn-top{min-height:38px;border-color:rgba(148,163,184,.14)}
#chat{padding:clamp(14px,3vw,26px);gap:16px}
#chat.empty-chat{justify-content:center;align-items:center}
.empty-welcome{width:100%;max-width:680px;margin:auto;text-align:center;padding:24px 16px 36px}
.empty-welcome h1{font-size:clamp(25px,5vw,34px);font-weight:800;color:#f8fafc;margin-bottom:10px}
.empty-welcome p{font-size:14px;color:#9aabc2;line-height:1.9}
.msg{line-height:1.9}.ai{background:linear-gradient(145deg,rgba(19,34,59,.98),rgba(13,23,41,.98));border-color:rgba(96,165,250,.15)}
.user{background:linear-gradient(135deg,#087ebc,#2563eb)}
.input-container{background:rgba(10,18,33,.98);border-top-color:rgba(125,180,220,.14);padding:10px clamp(10px,2vw,18px) max(10px,env(safe-area-inset-bottom))}
form#bar{border-radius:20px;border-color:rgba(96,165,250,.25);padding:7px;box-shadow:0 8px 30px rgba(0,0,0,.18)}
#msgInput{min-height:40px}#sendBtn{background:linear-gradient(135deg,#0284c7,#4f46e5)}
#sidebar{background:rgba(10,18,33,.99);border-left-color:rgba(125,180,220,.16)}
.side-action-btn{padding:11px 12px;border-color:rgba(148,163,184,.11)}
@media(max-width:650px){ #chat{padding:12px;gap:12px}.msg{max-width:96%;font-size:14px}.input-container{padding-left:8px;padding-right:8px}header{gap:6px}.h-title{font-size:15px}.empty-welcome{padding:10px 8px 24px}}

/* Full-screen voice experience */
#liveVoiceModal{background:radial-gradient(ellipse at 50% 42%,#142d50 0%,#080d19 58%,#050811 100%)!important;gap:0!important;padding:24px!important;overflow:hidden}
#liveVoiceModal .voice-shell{width:min(100%,560px);min-height:min(760px,92dvh);display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:clamp(22px,6vh,54px) 18px 22px}
#liveVoiceModal .voice-top{width:100%;display:flex;align-items:center;justify-content:space-between;color:#dbeafe}
#liveVoiceModal .voice-orb{width:clamp(170px,48vw,260px);height:clamp(170px,48vw,260px);border-radius:50%;display:grid;place-items:center;position:relative;background:radial-gradient(circle at 35% 30%,#8be4ff 0%,#299de5 22%,#3155bd 48%,#172b62 72%,#0b1530 100%);box-shadow:0 0 35px #168de766,0 0 100px #3155bd55,inset 0 0 35px #b7f1ff55;animation:voiceFloat 4s ease-in-out infinite}
#liveVoiceModal .voice-orb:before,#liveVoiceModal .voice-orb:after{content:"";position:absolute;inset:-15px;border:1px solid #66caff55;border-radius:50%;animation:voiceRing 3s ease-out infinite}
#liveVoiceModal .voice-orb:after{inset:-30px;animation-delay:1.4s}
#liveVoiceModal .voice-orb span{font-size:54px;filter:drop-shadow(0 3px 12px #001)}
#liveVoiceModal .voice-status{min-height:58px;text-align:center;color:#dbeafe;font-size:16px;line-height:1.8;white-space:pre-line}
#liveVoiceModal .voice-hint{color:#8198b8;font-size:12px;text-align:center}
#liveVoiceModal .voice-end{width:64px;height:64px;border-radius:50%;background:#e33b52;color:white;border:1px solid #ff8290;font-size:25px;box-shadow:0 8px 30px #e11d4855;cursor:pointer}
@keyframes voiceFloat{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-9px) scale(1.025)}}
@keyframes voiceRing{0%{transform:scale(.92);opacity:.8}100%{transform:scale(1.28);opacity:0}}
@media(prefers-reduced-motion:reduce){ #liveVoiceModal .voice-orb,#liveVoiceModal .voice-orb:before,#liveVoiceModal .voice-orb:after{animation:none}}
</style>
</head>
<body>
<header>
  <div style="display:flex;align-items:center;gap:10px">
    <button class="btn-top" type="button" onclick="toggleSide()" aria-label="فتح القائمة">☰</button>
    <div class="h-title">Mustafa AI <span class="badge">الفائق</span></div>
  </div>
  <a href="/?room=999" class="btn-top" style="text-decoration:none">＋ محادثة جديدة</a>
</header>
<div class="overlay" id="overlay" onclick="toggleSide()"></div>
<aside id="sidebar">
  <div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:10px;border-bottom:1px solid var(--border-color);flex-shrink:0">
    <strong style="color:var(--accent)">👑 أهلاً يا {{ user }}</strong>
    <button class="btn-top" onclick="toggleSide()">✕</button>
  </div>
  <a href="/?room=999" class="new-chat-btn">＋ محادثة جديدة</a>

  <div class="side-section-title">⚡ أدوات المدونة والسيو</div>
  <div style="display:flex;flex-direction:column;gap:6px;flex-shrink:0">
    <button type="button" class="side-action-btn" onclick="sidePrompt('ابحث في جوجل عن أهم الأخبار والمشاكل التقنية اليوم في اليمن والخليج لعام 2026 واقترح علي 3 أفكار مقالات جديدة لا تكرر مقالات مدونتي')">💡 اقتراح مقالات اليوم</button>
    <button type="button" class="side-action-btn" onclick="sidePrompt('ابحث في جوجل وافتح مصدرين للتحقق، ثم اكتب مقالاً تقنياً احترافياً لعام 2026 بطول 1200+ كلمة مع صورة بدون أشخاص وروابط داخلية حقيقية وتصنيفات دقيقة وانشره في مدونتي الآن')">✍️ نشر مقال احترافي</button>
    <button type="button" class="side-action-btn" onclick="toggleSide();openSeoTool()">🔗 رابط المقال ووصف البحث</button>
    <button type="button" class="side-action-btn" onclick="sidePrompt('حدّث مقال أسعار الذهب اليوم في اليمن (عدن وصنعاء) بالأرقام الحقيقية من نتائج البحث الآن')">🪙 تحديث أسعار الذهب</button>
    <button type="button" class="side-action-btn" onclick="sidePrompt('افحص مدونتي بالكامل عبر blogger_manager_bot(action=\"list\") و gsc_inspector(action=\"analytics\") واعرض تقريراً شاملاً بنقاط القوة والضعف')">🔍 فحص المدونة والسيو (GSC)</button>
    <button type="button" class="side-action-btn" onclick="sidePrompt('استدعِ gsc_inspector(action=\"analytics\") واعرض كلمات البحث والنقرات والظهور لآخر 30 يوماً حرفياً')">📊 تحليلات البحث (Analytics)</button>
  </div>

  <div class="side-section-title">🎨 أدوات الوسائط والنظام</div>
  <div style="display:flex;flex-direction:column;gap:6px;flex-shrink:0">
    <button type="button" class="side-action-btn" onclick="toggleSide();openImageStudio()">🎨 تصميم صورة احترافية</button>
    <button type="button" class="side-action-btn" onclick="toggleSide();openGallery()">🖼️ معرض الصور والفيديوهات</button>
    <button type="button" class="side-action-btn" onclick="toggleSide();openLiveVoice()">🎙️ محادثة صوتية حية</button>
    <button type="button" class="side-action-btn" onclick="checkSystemHealth()">🩺 فحص حالة النظام (/health)</button>
  </div>

  <div class="side-section-title">💬 المحادثات</div>
  <div style="flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:6px">
    {% for r in rooms %}
      <a href="/?room={{ r[0] }}" class="room-link {% if r[0]==cur_room %}active{% endif %}">💬 {{ r[1] }}</a>
    {% endfor %}
  </div>
</aside>

<div id="seoToolModal" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,.96);z-index:260;padding:16px;overflow-y:auto">
  <div style="max-width:650px;margin:5vh auto;background:#0e1b31;border:1px solid #294568;border-radius:18px;padding:18px;color:#f8fafc">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px"><h3 style="margin:0;color:#7dd3fc">أداة الرابط الثابت ووصف البحث</h3><button type="button" class="btn-top" onclick="closeSeoTool()">✕</button></div>
    <p style="color:#a9bdd5;font-size:13px;line-height:1.8;margin-bottom:12px">أدخل العنوان والمحتوى. ستقترح الأداة رابطاً إنجليزياً ووصفاً مختصراً، ثم تحفظهما داخل Mustafa AI قبل النشر.</p>
    <label for="seoTitle">عنوان المقال</label>
    <input id="seoTitle" type="text" maxlength="300" placeholder="عنوان المقال" style="width:100%;margin:6px 0 12px;padding:12px;background:#071225;color:white;border:1px solid #355477;border-radius:10px">
    <label for="seoContent">محتوى المقال</label>
    <textarea id="seoContent" rows="5" placeholder="الصق محتوى المقال هنا لاستخراج وصف مناسب..." style="width:100%;margin:6px 0 12px;padding:12px;background:#071225;color:white;border:1px solid #355477;border-radius:10px"></textarea>
    <button type="button" class="side-action-btn" onclick="previewSeoMetadata()">توليد الرابط والوصف</button>
    <label for="seoPermalink">الرابط الثابت (إنجليزي)</label>
    <input id="seoPermalink" type="text" maxlength="90" placeholder="clean-english-permalink" style="width:100%;margin:6px 0 12px;padding:12px;background:#071225;color:white;border:1px solid #355477;border-radius:10px;direction:ltr;text-align:left">
    <label for="seoDescription">وصف البحث</label>
    <textarea id="seoDescription" rows="3" maxlength="160" placeholder="وصف واضح لا يتجاوز 160 حرفاً" style="width:100%;margin:6px 0 6px;padding:12px;background:#071225;color:white;border:1px solid #355477;border-radius:10px"></textarea>
    <div id="seoCount" style="color:#94a3b8;font-size:12px;text-align:left;direction:ltr">0/160</div>
    <button id="seoSaveBtn" type="button" onclick="saveSeoMetadata()" style="width:100%;margin-top:12px;background:#0284c7;color:white;border:0;border-radius:10px;padding:13px;font-weight:800">حفظ بيانات SEO</button>
    <div id="seoToolStatus" style="margin-top:12px;color:#a9bdd5;font-size:13px;line-height:1.9;white-space:pre-line"></div>
  </div>
</div>
<div id="imageStudioModal" style="display:none;position:fixed;inset:0;background:rgba(2,6,23,.94);z-index:250;padding:18px;overflow-y:auto">
  <div style="max-width:620px;margin:8vh auto;background:#0e1b31;border:1px solid #294568;border-radius:18px;padding:18px;color:#f8fafc">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px"><h3 style="margin:0;color:#7dd3fc">🎨 استوديو تصميم الصور</h3><button type="button" class="btn-top" onclick="closeImageStudio()">✕</button></div>
    <p style="color:#a9bdd5;font-size:13px;line-height:1.8">اكتب وصف الصورة بالعربي، وسيحوّله المحرك إلى صورة. التوليد المجاني محدود مؤقتاً بصورة كل 45 ثانية تقريباً.</p>
    <textarea id="imagePrompt" rows="4" maxlength="1200" placeholder="مثال: تصميم واقعي لهاتف ذكي حديث على مكتب داكن، إضاءة سينمائية زرقاء، تفاصيل دقيقة، بدون كتابة أو شعارات..." style="width:100%;box-sizing:border-box;background:#071225;color:white;border:1px solid #355477;border-radius:12px;padding:13px;font:inherit;resize:vertical"></textarea>
    <div style="display:flex;gap:8px;margin-top:12px"><button id="imageGenerateBtn" type="button" onclick="generateImageDirect()" style="flex:1;background:linear-gradient(135deg,#0284c7,#4f46e5);color:white;border:0;border-radius:12px;padding:13px;font-weight:800">إنشاء الصورة</button><button type="button" onclick="document.getElementById('imagePrompt').value=''" style="background:#263b58;color:white;border:0;border-radius:12px;padding:13px">مسح</button></div>
    <div id="imageStudioStatus" style="margin-top:12px;color:#a9bdd5;font-size:13px;line-height:1.8"></div>
    <div id="imageStudioResult" style="margin-top:12px"></div>
  </div>
</div>
<div id="galleryModal" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.92);z-index:200;padding:16px;overflow-y:auto">
  <div style="max-width:750px;margin:10px auto;background:var(--bg-sidebar);border:1px solid var(--border-color);border-radius:16px;padding:16px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
      <h3 style="color:var(--accent)">🖼️ معرض الصور والفيديوهات</h3>
      <button class="btn-top" style="background:#dc2626;color:#fff;border:none" onclick="document.getElementById('galleryModal').style.display='none'">✕ إغلاق</button>
    </div>
    <div id="galleryGrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px"></div>
  </div>
</div>
<main id="chat" class="{% if not hist %}empty-chat{% endif %}">
  {% if not hist %}
    <section class="empty-welcome" aria-label="بدء محادثة">
      <h1>كيف أقدر أساعدك اليوم؟</h1>
      <p>اكتب سؤالك أو أرفق ملفاً، وسأساعدك في البحث والشرح والبرمجة وصناعة المحتوى.</p>
    </section>
  {% endif %}
  {% for sender, text, mtype, murl in hist %}
    <div class="msg {{ sender }}">
      {% if sender == 'ai' %}
        <div class="md-content">{{ text }}</div>
      {% else %}
        <div>{{ text }}</div>
      {% endif %}
      {% if mtype == 'image' and murl %}<img src="{{ murl }}" loading="lazy">{% elif mtype == 'video' and murl %}<video src="{{ murl }}" controls></video>{% endif %}
      
    </div>
  {% endfor %}
</main>
<div class="input-container">
  <div id="fileBadge"></div>
  <form id="bar" onsubmit="sendMsg(event)">
    <input type="hidden" id="roomId" value="{{ cur_room }}">
    <input type="file" id="imgFile" accept="image/*" hidden onchange="showAttached()">
    <input type="file" id="pdfFile" accept=".pdf" hidden onchange="showAttached()">
    <button type="button" class="icon-btn" onclick="document.getElementById('imgFile').click()">🖼️</button>
    <button type="button" class="icon-btn" onclick="document.getElementById('pdfFile').click()">📄</button>
    <textarea id="msgInput" rows="1" placeholder="اكتب رسالتك أو الصق هنا..." oninput="autoGrow(this)"></textarea>
    <button type="button" class="icon-btn" id="liveBtn" onclick="openLiveVoice()" title="محادثة صوتية حية">🎙️</button>
    <button type="submit" id="sendBtn">إرسال</button>
  </form>
</div>
<script>
function openImageStudio(){document.getElementById('imageStudioModal').style.display='block';}
function closeImageStudio(){document.getElementById('imageStudioModal').style.display='none';}
async function generateImageDirect(){
  const prompt=document.getElementById('imagePrompt').value.trim();
  const btn=document.getElementById('imageGenerateBtn');
  const status=document.getElementById('imageStudioStatus');
  const result=document.getElementById('imageStudioResult');
  if(!prompt){status.textContent='اكتب وصف الصورة أولاً.';return;}
  btn.disabled=true;btn.textContent='جاري إنشاء الصورة...';status.textContent='يتم الاتصال بمحرك الصور المجاني...';result.innerHTML='';
  try{
    const res=await fetch('/generate_image',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt})});
    const data=await res.json();
    if(!res.ok||!data.ok){status.textContent=data.reply||'تعذر إنشاء الصورة.';return;}
    status.textContent=data.reply||'تم إنشاء الصورة.';
    const img=document.createElement('img');img.src=data.image;img.alt=prompt;img.loading='lazy';img.style='display:block;width:100%;height:auto;border-radius:12px;margin-top:10px;border:1px solid #355477';
    result.appendChild(img);
    const a=document.createElement('a');a.href=data.image;a.target='_blank';a.rel='noopener';a.textContent='فتح الصورة بالحجم الكامل';a.style='display:inline-block;margin-top:10px;color:#7dd3fc';result.appendChild(a);
  }catch(e){status.textContent='تعذر الاتصال بالسيرفر. حاول مرة أخرى.';}
  finally{btn.disabled=false;btn.textContent='إنشاء الصورة';}
}
function formatMD(t){
  let s=t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  s=s.replace(/```[\w-]*\n([\s\S]*?)```/g,'<pre class="code-block"><button type="button" class="code-copy" onclick="copyCode(this)">📋 نسخ الكود</button><code>$1</code></pre>');
  s=s.replace(/^### (.*$)/gm,'<h3>$1</h3>');
  s=s.replace(/^## (.*$)/gm,'<h3>$1</h3>');
  s=s.replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>');
  s=s.replace(/\n/g,'<br>');
  return s;
}
document.querySelectorAll('.md-content').forEach(el=>{el.innerHTML=formatMD(el.textContent);});
const chatBox=document.getElementById('chat');
function messageText(msg){const content=msg.querySelector('.md-content')||msg.querySelector(':scope > div');if(!content)return '';const clone=content.cloneNode(true);clone.querySelectorAll('.code-copy').forEach(el=>el.remove());return (clone.innerText||clone.textContent||'').trim();}
async function copyCode(button){const code=button.parentElement.querySelector('code');const value=code?(code.innerText||code.textContent||''):'';try{if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(value);else{const area=document.createElement('textarea');area.value=value;area.style.position='fixed';area.style.opacity='0';document.body.appendChild(area);area.select();document.execCommand('copy');area.remove();}button.textContent='✅ تم النسخ';setTimeout(()=>button.textContent='📋 نسخ الكود',1400);}catch(e){button.textContent='⚠️ تعذر النسخ';}}
let activeSpeechButton=null;
function stopMessageSpeech(){if('speechSynthesis' in window)speechSynthesis.cancel();if(activeSpeechButton){activeSpeechButton.textContent='🔊 استماع';activeSpeechButton=null;}}
function speakMessage(button){const msg=button.closest('.msg');const txt=messageText(msg);if(!txt||!('speechSynthesis' in window))return;stopMessageSpeech();const utterance=new SpeechSynthesisUtterance(txt);utterance.lang='ar-SA';const voice=speechSynthesis.getVoices().find(v=>v.lang&&v.lang.toLowerCase().startsWith('ar'));if(voice)utterance.voice=voice;activeSpeechButton=button;button.textContent='⏸️ جارٍ القراءة';utterance.onend=utterance.onerror=()=>{if(activeSpeechButton===button){button.textContent='🔊 استماع';activeSpeechButton=null;}};speechSynthesis.speak(utterance);}
function editMessage(button){const msg=button.closest('.msg');const content=msg.querySelector(':scope > div:not(.msg-actions)');const input=document.getElementById('msgInput');if(!content||!input)return;input.value=(content.innerText||content.textContent||'').trim();autoGrow(input);input.focus();input.setSelectionRange(input.value.length,input.value.length);}
function retryMessage(button){const msg=button.closest('.msg');let previous=msg.previousElementSibling;while(previous&&!previous.classList.contains('user'))previous=previous.previousElementSibling;if(!previous)return;const content=previous.querySelector(':scope > div:not(.msg-actions)');if(!content)return;const input=document.getElementById('msgInput');input.value=(content.innerText||content.textContent||'').trim();autoGrow(input);sendMsg();}
async function copyMessage(button){const txt=messageText(button.closest('.msg'));try{if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(txt);else{const area=document.createElement('textarea');area.value=txt;area.style.position='fixed';area.style.opacity='0';document.body.appendChild(area);area.select();document.execCommand('copy');area.remove();}const old=button.textContent;button.textContent='✅ تم النسخ';setTimeout(()=>button.textContent=old,1400);}catch(e){button.textContent='⚠️ تعذر النسخ';}}
async function shareMessage(button){const txt=messageText(button.closest('.msg'));try{if(navigator.share)await navigator.share({title:'Mustafa AI',text:txt});else await copyMessage(button);}catch(e){if(e.name!=='AbortError')await copyMessage(button);}}
function messageFeedback(button){const group=button.parentElement;group.querySelectorAll('[data-feedback]').forEach(b=>{b.setAttribute('aria-pressed',String(b===button));});}
function addMessageActions(msg){if(!msg||msg.querySelector('.msg-actions'))return;const sender=msg.classList.contains('ai')?'ai':'user';const bar=document.createElement('div');bar.className='msg-actions';const make=(label,title,handler,attrs={})=>{const b=document.createElement('button');b.type='button';b.className='msg-action';b.textContent=label;b.title=title;b.setAttribute('aria-label',title);Object.entries(attrs).forEach(([k,v])=>b.setAttribute(k,v));b.addEventListener('click',()=>handler(b));bar.appendChild(b);};make('📋 نسخ','نسخ نص الرسالة',copyMessage);if(sender==='ai'){make('🔊 استماع','قراءة الرد بصوت',speakMessage);make('⏹️ إيقاف','إيقاف القراءة الصوتية',()=>stopMessageSpeech());make('↻ إعادة الرد','إعادة إرسال السؤال السابق',retryMessage);make('👍','تقييم الرد بأنه مفيد',messageFeedback,{'data-feedback':'up','aria-pressed':'false'});make('👎','تقييم الرد بأنه غير مفيد',messageFeedback,{'data-feedback':'down','aria-pressed':'false'});}else{make('✏️ تعديل','تعديل الرسالة قبل إرسالها',editMessage);}make('↗️ مشاركة','مشاركة الرسالة',shareMessage);msg.appendChild(bar);}
document.querySelectorAll('#chat .msg').forEach(addMessageActions);
chatBox.scrollTop=chatBox.scrollHeight;
function autoGrow(el){el.style.height='auto';el.style.height=Math.min(el.scrollHeight,120)+'px';}
function setPrompt(t){const i=document.getElementById('msgInput');i.value=t;autoGrow(i);i.focus();}
async function sidePrompt(t){
  toggleSide();
  let action='', query=t;
  if(t.includes('اقتراح مقالات اليوم')) action='suggest';
  else if(t.includes('افحص مدونتي بالكامل')) action='blog_audit';
  else if(t.includes('gsc_inspector(action="analytics")')) action='analytics';
  else if(t.startsWith('صمم صورة تقنية')) action='image';
  if(!action){setPrompt(t);await sendMsg();return;}
  const bubble=appendBubble('ai','⏳ جاري استدعاء الأداة مباشرة...');
  try{
    const res=await fetch('/quick_action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,query})});
    const data=await res.json();
    bubble.innerHTML=formatMD((data.reply||'انتهى التنفيذ.')+'\n\n**سجل التنفيذ الفعلي:**\n'+(data.tools||[]).map(x=>'• '+x.tool+': '+(x.status==='success'?'نجاح':'فشل')+'\n'+(x.result||'')).join('\n\n'));
    if(data.image){const im=document.createElement('img');im.src=data.image;im.alt='الصورة المنشأة';bubble.parentElement.appendChild(im);}
    if(!res.ok) bubble.style.borderColor='#b91c1c';
  }catch(e){bubble.textContent='⚠️ تعذر الاتصال بمسار تنفيذ الأدوات مباشرة.';}
}
function toggleSide(){document.getElementById('sidebar').classList.toggle('open');document.getElementById('overlay').classList.toggle('open');}
async function checkSystemHealth(){
  toggleSide();
  const b=appendBubble('ai','⏳ جاري فحص حالة النظام...');
  try{
    const r=await fetch('/health');const d=await r.json();
    const storage=d.storage||{}, integrations=d.integrations||{};
    const labels={github:'GitHub',render:'Render',blogger:'Blogger',search_console:'Google Search Console',google_cloud_gemini:'Google Cloud / Gemini',cloudflare:'Cloudflare',huggingface:'Hugging Face',openrouter:'OpenRouter',telegram:'Telegram',google_analytics:'Google Analytics',google_drive:'Google Drive',gmail:'Gmail',youtube:'YouTube'};
    const stateLabel=s=>s==='credentials_present'?'بيانات الربط موجودة — يلزم اختبار الاتصال':s==='incomplete'?'إعداد غير مكتمل':'غير مهيأ';
    const lines=Object.entries(labels).map(([k,label])=>'- '+label+': '+stateLabel((integrations[k]||{}).status)).join('\n');
    b.innerHTML=formatMD(`**🩺 تقرير فحص النظام (/health)**\n- الحالة: **${d.status}**\n- توقيت اليمن: **${d.time_yemen}**\n- مفاتيح Gemini المهيأة: ${d.gemini_key?'✅':'❌'} (${d.gemini_key_count??0})\n\n**حالة التكاملات (وجود الإعدادات لا يعني نجاح الاتصال):**\n${lines}\n- توليد صور Gemini المدفوع: ${integrations.paid_gemini_image_generation_enabled?'مسموح بالإعداد':'متوقف افتراضياً'}\n- فيديو Cloudflare المدفوع: ${(integrations.cloudflare||{}).paid_video_enabled?'مسموح بالإعداد':'متوقف افتراضياً'}\n\n- مفتاح الجلسة الثابت: ${d.secret_key_configured?'✅ مهيأ':'⚠️ غير مهيأ'}\n- التخزين: ${storage.persistent?'✅ SQLite على مسار قرص دائم':'⚠️ SQLite محلي غير دائم'}\n${storage.warning||'المحادثات والمهام محفوظة على مسار دائم.'}`);
  }catch(e){b.textContent='⚠️ تعذر فحص /health الآن.';}
}
function showAttached(){
  const im=document.getElementById('imgFile').files[0],pd=document.getElementById('pdfFile').files[0],b=document.getElementById('fileBadge');
  let n=[];if(im)n.push('🖼️ '+im.name);if(pd)n.push('📄 '+pd.name);
  b.style.display=n.length?'block':'none';b.textContent='المرفقات: '+n.join(' | ');
}
function speakText(btn){
  const txt=btn.parentElement.querySelector('div').innerText;
  speechSynthesis.cancel();
  const u=new SpeechSynthesisUtterance(txt);
  u.lang='ar-SA';
  const voices=speechSynthesis.getVoices();
  const arVoice=voices.find(v=>v.lang&&v.lang.toLowerCase().startsWith('ar'));
  if(arVoice) u.voice=arVoice;
  speechSynthesis.speak(u);
}
function openGallery(){
  const g=document.getElementById('galleryGrid');g.innerHTML='';
  document.querySelectorAll('#chat img').forEach((im,i)=>{g.innerHTML+=`<div style="background:#1e293b;border-radius:10px;overflow:hidden"><img src="${im.src}" style="width:100%;height:130px;object-fit:cover"><a href="${im.src}" download="img_${i+1}.png" target="_blank" style="display:block;text-align:center;padding:6px;background:#0284c7;color:#fff;text-decoration:none;font-size:12px">⬇️ تحميل</a></div>`;});
  if(!g.innerHTML)g.innerHTML='<p style="color:#94a3b8;grid-column:1/-1;text-align:center;padding:20px">لا توجد صور في المحادثة بعد.</p>';
  document.getElementById('galleryModal').style.display='block';
}
function appendBubble(sender,text,imgUrl,vidUrl){
  const div=document.createElement('div');div.className='msg '+sender;
  const c=document.createElement('div');
  if(sender==='ai'){c.className='md-content';c.innerHTML=formatMD(text);}else{c.textContent=text;}
  div.appendChild(c);
  if(imgUrl){const i=document.createElement('img');i.src=imgUrl;div.appendChild(i);}
  if(vidUrl){const v=document.createElement('video');v.src=vidUrl;v.controls=true;div.appendChild(v);}
  addMessageActions(div);
  chatBox.appendChild(div);chatBox.scrollTop=chatBox.scrollHeight;return c;
}
async function pollBackgroundTask(jobId, bubble, attempts=0){
  if(attempts>=180){
    bubble.textContent='⚠️ ما زالت المهمة قيد التنفيذ. لم ألغها؛ تحقق من المحادثة لاحقاً.';
    return;
  }
  try{
    const res=await fetch('/task_status/'+encodeURIComponent(jobId)+'?room='+encodeURIComponent(document.getElementById('roomId').value),{cache:'no-store'});
    const data=await res.json();
    if(!res.ok||data.status==='error'){
      bubble.textContent=data.reply||'تعذر جلب حالة المهمة.';
      return;
    }
    if(data.status==='pending'||data.status==='running'){
      bubble.textContent=data.status==='running'?'⚙️ يتم تنفيذ المهمة الآن...':'⏳ جاري تجهيز المهمة...';
      setTimeout(()=>pollBackgroundTask(jobId,bubble,attempts+1),2000);
      return;
    }
    bubble.innerHTML=formatMD(data.reply||(data.status==='success'?'تم التنفيذ.':'فشل التنفيذ.'));
    if(data.status==='failed')bubble.style.color='#f87171';
    if(data.image&&!bubble.parentElement.querySelector('[data-task-media="'+jobId+'"]')){
      const i=document.createElement('img');i.src=data.image;i.dataset.taskMedia=jobId;bubble.parentElement.appendChild(i);
    }
    if(data.video&&!bubble.parentElement.querySelector('[data-task-media="'+jobId+'"]')){
      const v=document.createElement('video');v.src=data.video;v.controls=true;v.dataset.taskMedia=jobId;bubble.parentElement.appendChild(v);
    }
    chatBox.scrollTop=chatBox.scrollHeight;
  }catch(err){
    setTimeout(()=>pollBackgroundTask(jobId,bubble,attempts+1),3000);
  }
}
async function sendMsg(e){
  if(e)e.preventDefault();
  const inp=document.getElementById('msgInput'),txt=inp.value.trim();
  const im=document.getElementById('imgFile').files[0],pd=document.getElementById('pdfFile').files[0];
  if(!txt&&!im&&!pd)return;
  appendBubble('user',txt||'📎 ملف مرفق');inp.value='';inp.style.height='auto';
  const fd=new FormData();fd.append('msg',txt);fd.append('room',document.getElementById('roomId').value);
  if(im)fd.append('image',im);if(pd)fd.append('pdf',pd);
  document.getElementById('imgFile').value='';document.getElementById('pdfFile').value='';showAttached();
  const aiB=appendBubble('ai','⏳ جاري المعالجة...');
  try{
    const res=await fetch('/chat',{method:'POST',body:fd});const data=await res.json();
    aiB.innerHTML=formatMD(data.reply||'تم التنفيذ.');
    if(data.job_id){pollBackgroundTask(data.job_id,aiB);return data.reply||'تم استلام المهمة.';}
    if(data.image){const i=document.createElement('img');i.src=data.image;aiB.parentElement.appendChild(i);}
    if(data.video){const v=document.createElement('video');v.src=data.video;v.controls=true;aiB.parentElement.appendChild(v);}
    return data.reply||'تم التنفيذ.';
  }catch(err){aiB.textContent='⚠️ تعذر الاتصال بالسيرفر، أعد المحاولة.';return null;}
  chatBox.scrollTop=chatBox.scrollHeight;
}
</script>
<div id="liveVoiceModal" style="display:none;position:fixed;inset:0;z-index:300;align-items:center;justify-content:center">
  <section class="voice-shell" role="dialog" aria-modal="true" aria-label="المحادثة الصوتية">
    <div class="voice-top">
      <div style="font-weight:800;font-size:18px">✦ Mustafa AI</div>
      <button type="button" onclick="closeLiveVoice()" aria-label="إغلاق" style="width:40px;height:40px;border-radius:50%;border:1px solid #45617f;background:#14243c;color:#eaf6ff;font-size:20px">×</button>
    </div>
    <div style="display:flex;flex-direction:column;align-items:center;gap:34px">
      <div class="voice-orb" aria-hidden="true"><span>✦</span></div>
      <div>
        <div id="liveStatus" class="voice-status">جاهز للمحادثة الصوتية</div>
        <div class="voice-hint">تحدث بشكل طبيعي، وسيعود للاستماع بعد انتهاء الرد</div>
      </div>
    </div>
    <button class="voice-end" type="button" onclick="closeLiveVoice()" aria-label="إنهاء المحادثة">■</button>
  </section>
</div><script>
let recognition = null;
let isLiveActive = false;

if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
  window.speechSynthesis.onvoiceschanged = function() {
    window.speechSynthesis.getVoices();
  };
}

async function waitForLiveTask(jobId, roomId, attempts=0) {
  if (!isLiveActive) return {status:'failed', reply:'تم إيقاف المحادثة الصوتية.'};
  if (attempts >= 180) {
    return {status:'failed', reply:'تأخر الرد الصوتي أكثر من المتوقع. يمكنك متابعة النتيجة في المحادثة النصية.'};
  }
  try {
    const res = await fetch('/task_status/' + encodeURIComponent(jobId) + '?room=' + encodeURIComponent(roomId), {cache:'no-store'});
    const data = await res.json();
    if (!res.ok || data.status === 'error') {
      return {status:'failed', reply:data.reply || 'تعذر متابعة المهمة الصوتية.'};
    }
    if (data.status === 'pending' || data.status === 'running') {
      await new Promise(resolve => setTimeout(resolve, 2000));
      return waitForLiveTask(jobId, roomId, attempts + 1);
    }
    return data;
  } catch (err) {
    await new Promise(resolve => setTimeout(resolve, 2500));
    return waitForLiveTask(jobId, roomId, attempts + 1);
  }
}

function openLiveVoice() {
  const modal = document.getElementById('liveVoiceModal');
  modal.style.display = 'flex';
  isLiveActive = true;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    document.getElementById('liveStatus').innerText = 'هذا المتصفح لا يدعم التعرف على الكلام. جرّب متصفحاً يدعم Speech Recognition.';
    isLiveActive = false;
    return;
  }
  document.getElementById('liveStatus').innerText = '🎙️ محادثة صوتية عبر المتصفح؛ تتم معالجة الرد في الخادم.';
  if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined') {
    startListening();
    return;
  }

  window.speechSynthesis.cancel();
  const welcomeUtterance = new SpeechSynthesisUtterance("أهلاً يا مصطفى، تفضل");
  welcomeUtterance.lang = 'ar-SA';
  const voices = window.speechSynthesis.getVoices();
  const arVoice = voices.find(v => v.lang && v.lang.toLowerCase().startsWith('ar'));
  if (arVoice) welcomeUtterance.voice = arVoice;
  welcomeUtterance.onend = function() {
    if (isLiveActive) startListening();
  };
  welcomeUtterance.onerror = function() {
    if (isLiveActive) startListening();
  };
  window.speechSynthesis.speak(welcomeUtterance);
}

function closeLiveVoice() {
  isLiveActive = false;
  if (recognition) {
    try { recognition.stop(); } catch(e) {}
  }
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  document.getElementById('liveVoiceModal').style.display = 'none';
}

function startListening() {
  if (!isLiveActive) return;
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    document.getElementById('liveStatus').innerText = 'المتصفح لا يدعم التعرف على الكلام.';
    isLiveActive = false;
    return;
  }
  recognition = new SpeechRecognition();
  recognition.lang = 'ar-SA';
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  document.getElementById('liveStatus').innerText = '🎙️ جاري الاستماع لصوتك... تحدث الآن';

  recognition.onresult = async function(event) {
    const speechToText = event.results[0][0].transcript;
    document.getElementById('liveStatus').innerText = '🗣️ قلت: "' + speechToText + '"\n⏳ جاري الرد...';
    appendBubble('user', speechToText);
    const aiB = appendBubble('ai', '⏳ جاري المعالجة...');
    const promptWithNote = speechToText + " (ملاحظة: هذه محادثة صوتية عبر المتصفح؛ أجب باختصار طبيعي في 3 جمل بدون رموز ماركداون)";
    const roomId = document.getElementById('roomId').value;
    const fd = new FormData();
    fd.append('msg', promptWithNote);
    fd.append('room', roomId);
    fd.append('voice_call', '1');

    try {
      const res = await fetch('/chat', {method:'POST', body:fd});
      let data = await res.json();
      if (data.job_id) data = await waitForLiveTask(data.job_id, roomId);
      const replyText = data.reply || (data.status === 'success' ? 'اكتمل الرد.' : 'تعذر إكمال الرد الصوتي.');
      aiB.innerHTML = formatMD(replyText);
      if (data.image) {
        const img = document.createElement('img');
        img.src = data.image;
        aiB.parentElement.appendChild(img);
      }
      if (data.video) {
        const video = document.createElement('video');
        video.src = data.video;
        video.controls = true;
        aiB.parentElement.appendChild(video);
      }
      if (replyText && isLiveActive && data.audio) {
        const audio = new Audio(data.audio);
        audio.onended = function() { if (isLiveActive) setTimeout(startListening, 500); };
        audio.onerror = function() { if (isLiveActive) speakLiveReply(replyText); };
        audio.play().catch(function() { if (isLiveActive) speakLiveReply(replyText); });
      } else if (replyText && isLiveActive) {
        speakLiveReply(replyText);
      } else if (isLiveActive) {
        startListening();
      }
    } catch (err) {
      aiB.textContent = '⚠️ تعذر الاتصال بالسيرفر، أعد المحاولة.';
      if (isLiveActive) startListening();
    }
  };

  recognition.onerror = function(event) {
    if (!isLiveActive) return;
    if (event && (event.error === 'not-allowed' || event.error === 'service-not-allowed' || event.error === 'audio-capture')) {
      document.getElementById('liveStatus').innerText = 'تعذر الوصول إلى الميكروفون. تحقق من إذن الميكروفون ثم أعد فتح المحادثة.';
      isLiveActive = false;
      return;
    }
    document.getElementById('liveStatus').innerText = 'انقطع التعرف على الكلام؛ سأحاول الاستماع مجدداً.';
    setTimeout(() => startListening(), 1200);
  };
  recognition.onend = function() {};
  try {
    recognition.start();
  } catch (err) {
    document.getElementById('liveStatus').innerText = 'تعذر بدء الاستماع. أعد فتح المحادثة الصوتية.';
  }
}

async function speakLiveReply(text) {
  if (!isLiveActive) return;
  const status = document.getElementById('liveStatus');
  if (!('speechSynthesis' in window) || typeof SpeechSynthesisUtterance === 'undefined') {
    status.innerText = 'ظهر الرد كتابةً، لكن المتصفح لا يدعم النطق الصوتي.';
    setTimeout(() => { if (isLiveActive) startListening(); }, 1200);
    return;
  }

  const cleanText = String(text || '')
    .replace(/https?:\/\/\S+/gi, '')
    .replace(/[`*#\-_~>]/g, '')
    .replace(/[\n\r]+/g, ' ')
    .trim();
  if (!cleanText) {
    status.innerText = 'وصل رد فارغ؛ سأعود للاستماع.';
    setTimeout(() => { if (isLiveActive) startListening(); }, 700);
    return;
  }

  const synth = window.speechSynthesis;
  status.innerText = '🔊 أجهّز الصوت العربي لقراءة الرد...';
  synth.cancel();
  synth.resume();

  // Android Chrome may populate its voice list asynchronously after the page opens.
  let voices = synth.getVoices();
  if (!voices.length) {
    await new Promise(resolve => {
      let settled = false;
      const finish = () => {
        if (settled) return;
        settled = true;
        synth.removeEventListener('voiceschanged', onVoices);
        clearTimeout(timer);
        resolve();
      };
      const onVoices = () => { voices = synth.getVoices(); if (voices.length) finish(); };
      const timer = setTimeout(finish, 1400);
      synth.addEventListener('voiceschanged', onVoices);
    });
    voices = synth.getVoices();
  }
  if (!isLiveActive) return;

  const utterance = new SpeechSynthesisUtterance(cleanText);
  utterance.lang = 'ar-SA';
  utterance.rate = 0.96;
  utterance.pitch = 1;
  const arVoice = voices.find(v => v.lang && /^ar([_-]|$)/i.test(v.lang));
  if (arVoice) utterance.voice = arVoice;

  let started = false;
  let finished = false;
  let startWatchdog = null;
  const resumeListening = (message) => {
    if (finished) return;
    finished = true;
    if (startWatchdog) clearTimeout(startWatchdog);
    if (!isLiveActive) return;
    if (message) status.innerText = message;
    setTimeout(() => { if (isLiveActive) startListening(); }, 900);
  };
  utterance.onstart = () => {
    started = true;
    if (startWatchdog) clearTimeout(startWatchdog);
    status.innerText = '🔊 مصطفى يتحدث الآن...';
  };
  utterance.onend = () => resumeListening('انتهى الرد الصوتي. أستمع لك الآن...');
  utterance.onerror = (event) => {
    const reason = event && event.error ? event.error : 'تعذر تشغيل الصوت';
    resumeListening('ظهر الرد كتابةً، لكن تعذر تشغيل الصوت (' + reason + '). تحقق من صوت الهاتف ومحرك تحويل النص إلى كلام.');
  };

  startWatchdog = setTimeout(() => {
    if (!started) {
      synth.cancel();
      resumeListening('لم يبدأ نطق الرد. تحقق من تفعيل تحويل النص إلى كلام في إعدادات الهاتف.');
    }
  }, 6500);

  synth.resume();
  synth.speak(utterance);
}
</script>
<div id="imgViewer" style="display:none;position:fixed;inset:0;background:rgba(0,0,0,0.92);z-index:999;flex-direction:column;align-items:center;justify-content:center;overflow:auto;">
  <div style="position:fixed;top:15px;display:flex;gap:8px;background:rgba(15,23,42,0.85);padding:8px 14px;border-radius:12px;border:1px solid #334155;z-index:1000;align-items:center;">
    <button type="button" onclick="zoomIn()" class="btn-top" title="تكبير">+</button>
    <button type="button" onclick="zoomOut()" class="btn-top" title="تصغير">-</button>
    <button type="button" onclick="resetZoom()" class="btn-top" title="إعادة الحجم">100%</button>
    <a id="lightboxDownload" href="#" download="image.png" target="_blank" class="btn-top" style="text-decoration:none" title="تحميل مباشر">⬇️ تحميل</a>
    <button type="button" onclick="closeImgViewer()" class="btn-top" style="background:#dc2626;color:#fff;border:none" title="إغلاق">✕</button>
  </div>
  <div style="flex:1;width:100%;height:100%;display:flex;align-items:center;justify-content:center;overflow:auto;padding:60px 20px 20px 20px;" onclick="if(event.target===this)closeImgViewer()">
    <img id="lightboxImg" src="" style="max-width:90vw;max-height:85vh;transition:transform 0.2s ease;cursor:grab;object-fit:contain;transform:scale(1);" alt="عرض الصورة">
  </div>
</div>

<script>
let currentScale = 1;
const lightbox = document.getElementById('imgViewer');
const lightboxImg = document.getElementById('lightboxImg');
const lightboxDownload = document.getElementById('lightboxDownload');

function openImgViewer(src) {
  lightboxImg.src = src;
  lightboxDownload.href = src;
  currentScale = 1;
  lightboxImg.style.transform = `scale(${currentScale})`;
  lightbox.style.display = 'flex';
}

function closeImgViewer() {
  lightbox.style.display = 'none';
  lightboxImg.src = '';
}

function zoomIn() {
  currentScale = Math.min(currentScale + 0.25, 3.0);
  lightboxImg.style.transform = `scale(${currentScale})`;
}

function zoomOut() {
  currentScale = Math.max(currentScale - 0.25, 0.5);
  lightboxImg.style.transform = `scale(${currentScale})`;
}

function resetZoom() {
  currentScale = 1.0;
  lightboxImg.style.transform = `scale(${currentScale})`;
}

document.addEventListener('click', function(e) {
  if (e.target && e.target.tagName === 'IMG' && e.target.closest('#chat')) {
    openImgViewer(e.target.src);
  }
});
</script>


<script>
function openSeoTool(){document.getElementById('seoToolModal').style.display='block';}
function closeSeoTool(){document.getElementById('seoToolModal').style.display='none';}
const seoArabicMap={'ا':'a','أ':'a','إ':'e','آ':'aa','ب':'b','ت':'t','ث':'th','ج':'j','ح':'h','خ':'kh','د':'d','ذ':'th','ر':'r','ز':'z','س':'s','ش':'sh','ص':'s','ض':'d','ط':'t','ظ':'z','ع':'a','غ':'gh','ف':'f','ق':'q','ك':'k','ل':'l','م':'m','ن':'n','ه':'h','ة':'h','و':'w','ي':'y','ى':'a','ؤ':'w','ئ':'y'};
function previewSeoMetadata(){
 const title=document.getElementById('seoTitle').value.trim();
 const content=document.getElementById('seoContent').value;
 if(!title){document.getElementById('seoToolStatus').textContent='اكتب عنوان المقال أولاً.';return;}
 let slug=Array.from(title.toLowerCase()).map(c=>seoArabicMap[c]??c).join('').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').replace(/-{2,}/g,'-').slice(0,90).replace(/-+$/,'');
 const plain=content.replace(/<[^>]*>/g,' ').replace(/\s+/g,' ').trim();
 const desc=(title+(plain?': '+plain:'')).slice(0,155).replace(/[ ,،؛-]+$/,'');
 document.getElementById('seoPermalink').value=slug;
 document.getElementById('seoDescription').value=desc;
 updateSeoCount();
 document.getElementById('seoToolStatus').textContent='تم توليد معاينة. راجع الرابط والوصف ثم احفظهما.';
}
function updateSeoCount(){const n=document.getElementById('seoDescription').value.length;document.getElementById('seoCount').textContent=n+'/160';}
document.getElementById('seoDescription').addEventListener('input',updateSeoCount);
async function saveSeoMetadata(){
 const title=document.getElementById('seoTitle').value.trim(), content=document.getElementById('seoContent').value;
 const permalink=document.getElementById('seoPermalink').value.trim(), search_description=document.getElementById('seoDescription').value.trim();
 const status=document.getElementById('seoToolStatus'), btn=document.getElementById('seoSaveBtn');
 if(!title||!permalink||!search_description){status.textContent='أكمل العنوان والرابط والوصف أولاً.';return;}
 btn.disabled=true;btn.textContent='جارٍ الحفظ...';
 try{
  const res=await fetch('/seo_metadata',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title,content,permalink,search_description})});
  const data=await res.json();
  if(!res.ok||!data.ok){status.textContent=data.error||'تعذر الحفظ.';return;}
  status.textContent='حُفظت البيانات داخل Mustafa AI. رقم السجل: '+data.id+'\n'+data.notice+'\n\nالرابط: '+data.permalink+'\nالوصف: '+data.search_description;
 }catch(e){status.textContent='تعذر الاتصال بالخادم.';}
 finally{btn.disabled=false;btn.textContent='حفظ بيانات SEO';}
}
</script>
</body>
</html>"""
