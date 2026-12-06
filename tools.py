import os, time, urllib.parse, requests, subprocess, re, io, contextlib, imageio_ffmpeg, xml.etree.ElementTree as ET
from pypdf import PdfReader
from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
H = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36"}

def read_pdf(file_stream):
    try:
        reader = PdfReader(file_stream)
        text = "\n".join([p.extract_text() or "" for p in reader.pages[:15]])
        return text[:6000] if text.strip() else "ملف PDF فارغ أو عبارة عن صور ممسوحة."
    except Exception as e:
        return f"خطأ في قراءة PDF: {e}"

def read_url(u):
    try:
        r = requests.get(u, headers=H, timeout=15)
        t = re.sub(r"<(script|style).*?>.*?</\1>", "", r.text, flags=re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()[:4500]
    except Exception as e:
        return f"تعذر فتح الرابط: {e}"

def web_search(q):
    results = []
    try:
        encoded_q = urllib.parse.quote(q)
        rss_url = f"https://news.google.com/rss/search?q={encoded_q}&hl=ar&gl=YE&ceid=YE:ar"
        r = requests.get(rss_url, headers=H, timeout=15)
        if r.status_code == 200:
            root = ET.fromstring(r.text)
            for item in root.findall('.//item')[:6]:
                title = item.find('title').text if item.find('title') is not None else ""
                pub_date = item.find('pubDate').text if item.find('pubDate') is not None else ""
                link = item.find('link').text if item.find('link') is not None else ""
                results.append(f"العنوان: {title}\nالتاريخ: {pub_date}\nالرابط: {link}")
    except Exception:
        pass

    try:
        d = "lite." + "duckduckgo." + "com/lite/"
        r = requests.post(f"https://{d}", data={"q": q}, headers=H, timeout=15)
        sn = re.findall(r"result-snippet'>(.*?)</td>", r.text, re.S)
        lk = re.findall(r"result-link' href='(.*?)'", r.text)
        for i in range(min(6, len(sn))):
            snippet = re.sub(r"<[^>]+>", "", sn[i]).strip()
            link = lk[i] if i < len(lk) else ""
            results.append(f"النتيجة: {snippet}\nالرابط: {link}")
    except Exception:
        pass

    if results:
        return "\n---\n".join(results[:6])
    return "لم تتوفر نتائج بحث حية."

def run_python(code):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(code, {"__builtins__": {"print": print, "range": range, "len": len, "sum": sum, "min": min, "max": max, "round": round, "abs": abs, "int": int, "float": float, "str": str, "list": list, "dict": dict, "sorted": sorted}})
        return buf.getvalue().strip() or "تم التنفيذ بنجاح بدون مخرجات نصية."
    except Exception as e:
        return f"خطأ برمجي: {e}"

def make_tts(text):
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", text)).strip()[:450]
    os.makedirs("static/outputs", exist_ok=True)
    fn = f"tts_{int(time.time())}.mp3"
    fp = os.path.join("static", "outputs", fn)
    
    api_key = os.environ.get("GEMINI_API_KEY")
    success = False
    if api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateAudio?key={api_key}"
            headers = {"Content-Type": "application/json"}
            payload = {
                "contents": [{"parts": [{"text": clean}]}],
                "audioConfig": {"audioEncoding": "MP3"}
            }
            res = requests.post(url, json=payload, headers=headers, timeout=20)
            if res.status_code == 200:
                data = res.json()
                audio_content = None
                try:
                    candidate = data.get("candidates", [])[0]
                    part = candidate.get("content", {}).get("parts", [])[0]
                    if "inlineData" in part:
                        import base64
                        audio_content = base64.b64decode(part["inlineData"]["data"])
                    elif "audioBytes" in part:
                        import base64
                        audio_content = base64.b64decode(part["audioBytes"])
                except Exception:
                    pass
                
                if audio_content:
                    with open(fp, "wb") as f:
                        f.write(audio_content)
                    success = True
        except Exception:
            pass

    if not success:
        try:
            from gtts import gTTS
            tts = gTTS(text=clean, lang='ar')
            tts.save(fp)
            success = True
        except Exception:
            pass

    if not success:
        subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", fp], check=True)

    return f"/static/outputs/{fn}"

def get_ar_font(size=46):
    fp = "/tmp/ar_font.ttf"
    if not os.path.exists(fp):
        u = "raw." + "githubusercontent." + "com/google/fonts/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf"
        r = requests.get(f"https://{u}", timeout=20)
        if r.status_code == 200: open(fp, "wb").write(r.content)
    return ImageFont.truetype(fp, size) if os.path.exists(fp) else ImageFont.load_default()

def make_image(prompt, overlay_text="", width=1024, height=1024):
    os.makedirs("static/outputs", exist_ok=True)
    fn = f"img_{int(time.time())}.jpg"
    fp = os.path.join("static", "outputs", fn)
    p = "image." + "pollinations." + "ai/prompt"
    r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:85])}?width={width}&height={height}&nologo=true", headers=H, timeout=60)
    if r.status_code != 200: return None
    open(fp, "wb").write(r.content)
    if overlay_text.strip():
        try:
            im = Image.open(fp).convert("RGBA")
            ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
            dr = ImageDraw.Draw(ov)
            reshaped = arabic_reshaper.reshape(overlay_text.strip()[:90])
            bidi_txt = get_display(reshaped)
            fnt = get_ar_font(max(36, im.width // 20))
            bb = dr.textbbox((0, 0), bidi_txt, font=fnt)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            x, y = (im.width - tw) // 2, im.height - th - 75
            dr.rounded_rectangle([x - 30, y - 20, x + tw + 30, y + th + 25], radius=22, fill=(10, 15, 28, 195))
            dr.text((x, y), bidi_txt, font=fnt, fill=(255, 255, 255, 255))
            Image.alpha_composite(im, ov).convert("RGB").save(fp, quality=95)
        except Exception:
            pass
    return f"/static/outputs/{fn}"

def make_video(script, prompt):
    os.makedirs("static/outputs", exist_ok=True)
    ts = int(time.time())
    clean = re.sub(r"\s+", " ", re.sub(r"[^\u0600-\u06FF0-9\s،؟.]", " ", script)).strip()
    aud = os.path.join("static", "outputs", f"tmp_a_{ts}.mp3")
    vname = f"vid_{ts}.mp4"
    vpath = os.path.join("static", "outputs", vname)
    p = "image." + "pollinations." + "ai/prompt"
    
    subprocess.run(["edge-tts", "--voice", "ar-SA-HamedNeural", "--text", clean, "--write-media", aud], check=True)
    
    clips, temps = [], [aud]
    angles = ["cinematic wide shot", "dynamic close up", "dramatic lighting angle"]
    for i, ang in enumerate(angles):
        ip = os.path.join("static", "outputs", f"tmp_i_{ts}_{i}.jpg")
        cp = os.path.join("static", "outputs", f"tmp_c_{ts}_{i}.mp4")
        temps.extend([ip, cp])
        r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:45])}%20{urllib.parse.quote(ang)}?width=512&height=896&nologo=true&seed={ts+i*7}", headers=H, timeout=60)
        open(ip, "wb").write(r.content)
        vf = "scale=1024:1792,zoompan=z='min(zoom+0.0015,1.15)':d=75:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=512x896"
        subprocess.run([FFMPEG, "-y", "-i", ip, "-vf", vf, "-t", "2.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", cp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(cp)
    lf = os.path.join("static", "outputs", f"tmp_l_{ts}.txt")
    temps.append(lf)
    open(lf, "w").writelines([f"file '{os.path.abspath(c)}'\n" for c in clips])
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lf, "-i", aud, "-c:v", "copy", "-c:a", "aac", "-shortest", vpath], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in temps:
        if os.path.exists(f): os.remove(f)
    return f"/static/outputs/{vname}"

def blogger_manager(action, title="", content="", labels="", post_id=""):
    blog_id = (os.environ.get("BLOG_ID") or "").strip()
    client_id = (os.environ.get("BLOGGER_CLIENT_ID") or "").strip()
    client_secret = (os.environ.get("BLOGGER_CLIENT_SECRET") or "").strip()
    refresh_token = (os.environ.get("BLOGGER_REFRESH_TOKEN") or "").strip()

    if not all([blog_id, client_id, client_secret, refresh_token]):
        return "خطأ: متغيرات البيئة الخاصة بـ Blogger غير مكتملة (BLOG_ID, BLOGGER_CLIENT_ID, BLOGGER_CLIENT_SECRET, BLOGGER_REFRESH_TOKEN)."

    # Refresh Access Token
    token_url = "https://oauth2.googleapis.com/token"
    token_data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token"
    }
    try:
        tr = requests.post(token_url, data=token_data, timeout=15)
        if tr.status_code != 200:
            return f"فشل تجديد توكن البلوجر: {tr.text}"
        access_token = tr.json().get("access_token")
        if not access_token:
            return f"فشل الحصول على access_token من استجابة جوجل: {tr.text}"
    except Exception as e:
        return f"خطأ أثناء الاتصال بمزود التوكن: {e}"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    api_base = f"https://www.googleapis.com/blogger/v3/blogs/{blog_id}/posts"

    try:
        if action == "post":
            payload = {
                "title": title,
                "content": content,
                "labels": [l.strip() for l in labels.split(",") if l.strip()] if labels else []
            }
            res = requests.post(api_base, headers=headers, json=payload, timeout=20)
            if res.status_code in (200, 201):
                data = res.json()
                return f"تم نشر المقال بنجاح! الرابط: {data.get('url', 'غير متوفر')}"
            return f"فشل نشر المقال: {res.text}"

        elif action == "list":
            res = requests.get(api_base, headers=headers, params={"maxResults": 10}, timeout=20)
            if res.status_code == 200:
                posts = res.json().get("items", [])
                if not posts: return "لا توجد مقالات منشورة في المدونة."
                out = []
                for p in posts:
                    out.append(f"- المعرف: {p.get('id')} | العنوان: {p.get('title')} | الرابط: {p.get('url')}")
                return "\n".join(out)
            return f"فشل جلب المقالات: {res.text}"

        elif action == "update":
            if not post_id:
                return "خطأ: يجب تحديد معرف المقال (post_id) لتعديله."
            payload = {}
            if title: payload["title"] = title
            if content: payload["content"] = content
            if labels: payload["labels"] = [l.strip() for l in labels.split(",") if l.strip()]
            
            res = requests.patch(f"{api_base}/{post_id}", headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                data = res.json()
                return f"تم تعديل المقال بنجاح! الرابط: {data.get('url', 'غير متوفر')}"
            return f"فشل تعديل المقال: {res.text}"
        else:
            return "عملية بلوجر غير معروفة (اختر: post, list, update)."
    except Exception as e:
        return f"خطأ في تنفيذ عملية Blogger API: {e}"
