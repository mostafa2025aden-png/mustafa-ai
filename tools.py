import os, time, urllib.parse, requests, subprocess, re, io, contextlib, imageio_ffmpeg, base64, json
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
    try:
        d = "lite." + "duckduckgo." + "com/lite/"
        r = requests.post(f"https://{d}", data={"q": q}, headers=H, timeout=15)
        sn = re.findall(r"result-snippet'>(.*?)</td>", r.text, re.S)
        lk = re.findall(r"result-link' href='(.*?)'", r.text)
        out = [re.sub(r"<[^>]+>", "", s).strip() for s in sn[:4]]
        if lk and lk[0].startswith("http"):
            out.append("محتوى المصدر الأول:\n" + read_url(lk[0])[:1500])
        return "\n".join(out) or "لم تتوفر نتائج بحث حية."
    except Exception as e:
        return str(e)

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
    
    success = False
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-2.1:generateContent?key={api_key}"
            payload = {
                "contents": [{"parts": [{"text": f"Generate an image: {prompt}"}]}]
            }
            res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=30)
            if res.status_code == 200:
                data = res.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for part in parts:
                        inline_data = part.get("inlineData") or part.get("inline_data")
                        if inline_data and "data" in inline_data:
                            img_bytes = base64.b64decode(inline_data["data"])
                            # حفظ وتحويل لـ jpg
                            image_obj = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                            image_obj.save(fp, "JPEG", quality=95)
                            success = True
                            break
        except Exception:
            pass

    if not success:
        try:
            p = "image." + "pollinations." + "ai/prompt"
            r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:85])}?width={width}&height={height}&nologo=true", headers=H, timeout=60)
            if r.status_code == 200:
                open(fp, "wb").write(r.content)
                success = True
        except Exception:
            pass

    if not success or not os.path.exists(fp):
        return None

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
        r = requests.get(f"https://{p}/{urllib.parse.quote(prompt[:45])}%20{urllib.parse.quote(ang)}?width=720&height=1280&nologo=true&seed={ts+i*7}", headers=H, timeout=60)
        open(ip, "wb").write(r.content)
        vf = "scale=1440:2560,zoompan=z='min(zoom+0.0015,1.15)':d=75:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=720x1280"
        subprocess.run([FFMPEG, "-y", "-i", ip, "-vf", vf, "-t", "2.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", cp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        clips.append(cp)
    lf = os.path.join("static", "outputs", f"tmp_l_{ts}.txt")
    temps.append(lf)
    open(lf, "w").writelines([f"file '{os.path.abspath(c)}'\n" for c in clips])
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lf, "-i", aud, "-c:v", "copy", "-c:a", "aac", "-shortest", vpath], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for f in temps:
        if os.path.exists(f): os.remove(f)
    return f"/static/outputs/{vname}"
